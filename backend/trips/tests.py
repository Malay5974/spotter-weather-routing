import json
from datetime import datetime, timedelta, timezone
from unittest import TestCase, mock

import requests
from django.test import Client

from .geo import checkpoints_for_route, point_at_fraction
from .providers import ProviderError, _get_json, weather_at
from .risk import classify_weather, recommendation_key, recommendation_reason, summarize_route


class RiskRulesTests(TestCase):
    def test_thresholds_and_load_overrides(self):
        cases = [
            (24.99, 0, 0, 30000, "low"),
            (25, 0, 0, 30000, "moderate"),
            (35, 0, 0, 40000, "high"),
            (35, 0, 0, 40001, "severe"),
            (45, 0, 0, 30000, "severe"),
            (45, 0, 0, 30001, "no-travel"),
            (55, 0, 0, 0, "no-travel"),
            (0, .10, 0, 0, "moderate"),
            (0, .25, 0, 0, "high"),
            (0, .50, 0, 0, "severe"),
            (0, 1.00, 0, 0, "severe"),
            (0, 1.01, 0, 0, "no-travel"),
            (0, 0, .5, 0, "moderate"),
            (0, 0, 1.0, 0, "high"),
            (0, 0, 2.0, 0, "severe"),
            (0, 0, 3.01, 0, "no-travel"),
        ]
        for wind, rain, snow, load, expected in cases:
            with self.subTest(wind=wind, rain=rain, snow=snow, load=load):
                self.assertEqual(classify_weather(wind, rain, snow, load)["level"], expected)

    def test_route_ranking_prioritizes_no_travel_then_severe_miles(self):
        safe = {"risk_miles": {"no-travel": 0, "severe": 2, "high": 8}, "average_risk": 2, "duration_seconds": 12000}
        blocked = {"risk_miles": {"no-travel": 1, "severe": 0, "high": 0}, "average_risk": 1, "duration_seconds": 8000}
        self.assertLess(recommendation_key(safe), recommendation_key(blocked))
        assert summarize_route([
            {"mile": 0, "risk": {"score": 1}},
            {"mile": 10, "risk": {"score": 3}},
            {"mile": 20, "risk": {"score": 2}},
        ], 3600)["risk_miles"]["severe"] == 10

    def test_average_risk_breaks_weather_mile_tie_before_travel_time(self):
        faster = {"risk_miles": {"no-travel": 0, "severe": 0, "high": 25}, "average_risk": .35, "duration_seconds": 4 * 3600 + 37 * 60}
        lower_average_risk = {"risk_miles": {"no-travel": 0, "severe": 0, "high": 25}, "average_risk": .28, "duration_seconds": 5 * 3600 + 42 * 60}
        self.assertLess(recommendation_key(lower_average_risk), recommendation_key(faster))
        reason = recommendation_reason([
            {"name": "Route 1", "summary": faster},
            {"name": "Route 3", "summary": lower_average_risk},
        ])
        self.assertIn("Route 3 and Route 1 tie", reason)
        self.assertIn("0.28/4 vs 0.35/4", reason)


class RouteSamplingTests(TestCase):
    def test_spacing_includes_origin_and_destination(self):
        route = {"id": "x", "distance_miles": 55, "duration_seconds": 5500, "polyline": [[0, 0], [0, 1]]}
        start = datetime(2026, 1, 1, tzinfo=timezone.utc)
        points = checkpoints_for_route(route, 25, start)
        self.assertEqual([point["mile"] for point in points], [0, 25, 50, 55])
        self.assertEqual(datetime.fromisoformat(points[-1]["eta"]), start + timedelta(seconds=5500))

    def test_route_sampling_handles_repeated_polyline_points(self):
        points = [[0, 0], [0, 0], [0, 1], [0, 2]]
        self.assertEqual(point_at_fraction(points, .5), [0, 1])
        route = {"id": "x", "distance_miles": 20, "duration_seconds": 1200, "polyline": points}
        checkpoints = checkpoints_for_route(route, 10, datetime(2026, 1, 1, tzinfo=timezone.utc))
        self.assertEqual(checkpoints[1]["position"], [0, 1])


class WeatherProviderTests(TestCase):
    @mock.patch("trips.providers.requests.get")
    def test_http_failure_identifies_provider_and_status_without_url_or_key(self, get):
        response = get.return_value
        response.status_code = 429
        response.raise_for_status.side_effect = requests.HTTPError(response=response)
        with self.assertRaisesRegex(ProviderError, r"Open-Meteo weather rate limit reached \(HTTP 429\)") as error:
            _get_json("https://api.open-meteo.com/v1/forecast", {}, {"Authorization": "secret"}, provider="Open-Meteo weather")
        self.assertNotIn("secret", str(error.exception))
        self.assertEqual(get.call_count, 1)

    @mock.patch("trips.providers.sleep")
    @mock.patch("trips.providers.requests.get")
    def test_temporary_provider_server_error_is_retried_once(self, get, sleep_mock):
        failed = mock.Mock(status_code=503)
        failed.raise_for_status.side_effect = requests.HTTPError(response=failed)
        success = mock.Mock()
        success.json.return_value = {"features": []}
        get.side_effect = [failed, success]
        self.assertEqual(_get_json("https://api.heigit.org/pelias/v1/search", {}, provider="HeiGIT geocoding"), {"features": []})
        self.assertEqual(get.call_count, 2)
        sleep_mock.assert_called_once_with(0.5)

    def test_hourly_snowfall_is_converted_from_centimeters_to_inches(self):
        forecast = {"hourly": {"time": ["2026-01-01T12:00"], "wind_speed_10m": [35], "rain": [.1], "showers": [.15], "snowfall": [2.54]}}
        weather = weather_at(forecast, datetime(2026, 1, 1, 12, tzinfo=timezone.utc))
        self.assertEqual(weather, {"wind_mph": 35, "rain_in_hr": .25, "snow_in_hr": 1})

    def test_weather_below_threshold_stays_low_without_premature_rounding(self):
        forecast = {"hourly": {"time": ["2026-01-01T12:00"], "wind_speed_10m": [24.996], "rain": [.096], "showers": [0], "snowfall": [0]}}
        weather = weather_at(forecast, datetime(2026, 1, 1, 12, tzinfo=timezone.utc))
        self.assertEqual(weather["wind_mph"], 24.996)
        self.assertEqual(weather["rain_in_hr"], .096)
        self.assertEqual(classify_weather(**weather, load_weight_lb=0)["level"], "low")


class ApiTests(TestCase):
    def setUp(self):
        self.client = Client()
        self.payload = {
            "origin": "Chicago, IL", "destination": "Detroit, MI",
            "departure_at": (datetime.now(timezone.utc) + timedelta(hours=1)).isoformat(),
            "load_weight_lb": 32000, "spacing_miles": 25,
        }

    @mock.patch.dict("os.environ", {"ORS_API_KEY": ""})
    def test_sample_trip_is_labeled_and_recommendation_matches_ranking(self):
        response = self.client.post("/api/trips/plan/", data=json.dumps(self.payload), content_type="application/json")
        self.assertEqual(response.status_code, 200)
        plan = response.json()
        self.assertEqual(plan["mode"], "sample")
        self.assertEqual(len(plan["routes"]), 3)
        unique_positions = {tuple(point["position"]) for route in plan["routes"] for point in route["checkpoints"]}
        self.assertEqual(len(plan["heatmap"]), len(unique_positions))
        self.assertEqual({tuple(point["position"]) for point in plan["heatmap"]}, unique_positions)
        self.assertTrue(all(len(point["levels"]) == 49 for point in plan["heatmap"]))
        self.assertEqual(len(plan["forecast_summary"]), 49)
        for hour, summary in enumerate(plan["forecast_summary"]):
            self.assertEqual(summary["risk_counts"], [sum(point["levels"][hour] == score for point in plan["heatmap"]) for score in range(5)])
            self.assertGreaterEqual(summary["peak_wind_mph"], 0)
        winner = min(plan["routes"], key=lambda route: recommendation_key(route["summary"]))
        self.assertEqual(plan["recommended_route_id"], winner["id"])

    @mock.patch.dict("os.environ", {"ORS_API_KEY": ""})
    def test_rejects_unsupported_sample_route(self):
        self.payload["destination"] = "New York, NY"
        response = self.client.post("/api/trips/plan/", data=json.dumps(self.payload), content_type="application/json")
        self.assertEqual(response.status_code, 400)

    @mock.patch.dict("os.environ", {"ORS_API_KEY": "configured-test-key"})
    @mock.patch("trips.service.geocode_ors")
    def test_severe_sample_bypasses_live_provider_and_is_labeled(self, geocode):
        self.payload["load_weight_lb"] = 40001
        self.payload["scenario"] = "severe-sample"
        response = self.client.post("/api/trips/plan/", data=json.dumps(self.payload), content_type="application/json")
        self.assertEqual(response.status_code, 200)
        plan = response.json()
        self.assertEqual(plan["mode"], "sample")
        self.assertIn("not live", plan["notice"])
        self.assertEqual(len(plan["routes"]), 3)
        self.assertTrue(any(point["risk"]["level"] == "severe" for route in plan["routes"] for point in route["checkpoints"]))
        geocode.assert_not_called()

    @mock.patch.dict("os.environ", {"ORS_API_KEY": "configured-test-key"})
    def test_rejects_unknown_test_scenario(self):
        self.payload["scenario"] = "unknown"
        response = self.client.post("/api/trips/plan/", data=json.dumps(self.payload), content_type="application/json")
        self.assertEqual(response.status_code, 400)

    @mock.patch.dict("os.environ", {"ORS_API_KEY": "configured-test-key"})
    @mock.patch("trips.service.weather_at", return_value={"wind_mph": 0, "rain_in_hr": 0, "snow_in_hr": 0})
    @mock.patch("trips.service.get_open_meteo_forecasts", return_value=[{}, {}])
    @mock.patch("trips.service.get_ors_routes")
    @mock.patch("trips.service.geocode_ors")
    def test_shared_route_endpoints_use_one_forecast_per_position(self, geocode, routes, forecasts, _weather):
        geocode.side_effect = [
            {"label": "Start", "position": [0, 0]},
            {"label": "Finish", "position": [0, 1]},
        ]
        routes.return_value = [
            {"id": f"route-{index}", "name": f"Route {index}", "distance_miles": 10, "duration_seconds": 600, "polyline": [[0, 0], [0, 1]]}
            for index in range(2)
        ]
        self.payload.update({"origin": "Start", "destination": "Finish"})
        response = self.client.post("/api/trips/plan/", data=json.dumps(self.payload), content_type="application/json")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.json()["heatmap"]), 2)
        self.assertEqual(response.json()["forecast_summary"][0]["risk_counts"], [2, 0, 0, 0, 0])
        forecasts.assert_called_once_with([[0, 0], [0, 1]])
