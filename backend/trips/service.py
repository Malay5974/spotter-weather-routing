import os
from datetime import datetime, timedelta, timezone

from .demo import CHICAGO, DEMO_ROUTES, DETROIT, demo_weather
from .geo import checkpoints_for_route
from .providers import geocode_ors, get_ors_routes, get_open_meteo_forecasts, weather_at
from .risk import classify_weather, recommendation_key, recommendation_reason, summarize_route


def plan_trip(origin_query: str, destination_query: str, departure_at: datetime, load_weight_lb: float, spacing_miles: int, scenario: str | None = None) -> dict:
    key = os.getenv("ORS_API_KEY", "")
    demo = scenario == "severe-sample" or not key
    if demo:
        if origin_query.strip().lower() not in ("chicago", "chicago, il", "chicago, illinois") or destination_query.strip().lower() not in ("detroit", "detroit, mi", "detroit, michigan"):
            raise ValueError("Sample mode supports Chicago, IL to Detroit, MI. Add ORS_API_KEY for other trips.")
        origin, destination = CHICAGO, DETROIT
        routes = [dict(route) for route in DEMO_ROUTES]
    else:
        origin = geocode_ors(origin_query, key)
        destination = geocode_ors(destination_query, key)
        routes = get_ors_routes(origin, destination, key)

    all_checkpoints = []
    for route in routes:
        route["checkpoints"] = checkpoints_for_route(route, spacing_miles, departure_at)
        all_checkpoints.extend(route["checkpoints"])
    if len(all_checkpoints) > 250:
        raise ValueError("Trip is too long for this checkpoint spacing. Select 25 or 50 miles.")

    unique_positions = list(dict.fromkeys(tuple(point["position"]) for point in all_checkpoints))
    forecasts = [] if demo else get_open_meteo_forecasts([list(position) for position in unique_positions])
    forecast_by_position = dict(zip(unique_positions, forecasts))
    forecast_start = datetime.now(timezone.utc).replace(second=0, microsecond=0)
    for route in routes:
        for checkpoint in route["checkpoints"]:
            eta = datetime.fromisoformat(checkpoint["eta"])
            source = forecast_by_position.get(tuple(checkpoint["position"]))
            weather = demo_weather(checkpoint["position"], eta) if demo else weather_at(source, eta)
            checkpoint["weather"] = weather
            checkpoint["risk"] = classify_weather(**weather, load_weight_lb=load_weight_lb)
        route["summary"] = summarize_route(route["checkpoints"], route["duration_seconds"])

    heatmap = []
    forecast_summary = [
        {"risk_counts": [0] * 5, "peak_wind_mph": 0, "peak_rain_in_hr": 0, "peak_snow_in_hr": 0}
        for _ in range(49)
    ]
    for position in unique_positions:
        source = forecast_by_position.get(position)
        levels = []
        for hour, summary in enumerate(forecast_summary):
            instant = forecast_start + timedelta(hours=hour)
            sample = demo_weather(position, instant) if demo else weather_at(source, instant)
            score = classify_weather(**sample, load_weight_lb=load_weight_lb)["score"]
            levels.append(score)
            summary["risk_counts"][score] += 1
            summary["peak_wind_mph"] = max(summary["peak_wind_mph"], sample["wind_mph"])
            summary["peak_rain_in_hr"] = max(summary["peak_rain_in_hr"], sample["rain_in_hr"])
            summary["peak_snow_in_hr"] = max(summary["peak_snow_in_hr"], sample["snow_in_hr"])
        heatmap.append({"position": list(position), "levels": levels})

    recommended = min(routes, key=lambda route: recommendation_key(route["summary"]))
    if scenario == "severe-sample":
        notice = "Illustrative Severe test scenario for Chicago to Detroit. Routes and weather are not live."
    elif demo:
        notice = "Illustrative routes and weather for Chicago to Detroit. Add a HeiGIT API key for live trips."
    else:
        notice = "HeiGIT may return fewer than three routes; its hosted alternative-route limit is 100 km. Routes and forecasts are estimates."
    return {
        "mode": "sample" if demo else "live",
        "origin": origin,
        "destination": destination,
        "departure_at": departure_at.isoformat(),
        "load_weight_lb": load_weight_lb,
        "spacing_miles": spacing_miles,
        "forecast_start": forecast_start.isoformat(),
        "routes": routes,
        "recommended_route_id": recommended["id"],
        "recommendation_reason": recommendation_reason(routes),
        "heatmap": heatmap,
        "forecast_summary": forecast_summary,
        "notice": notice,
    }
