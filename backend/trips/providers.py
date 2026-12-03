from datetime import datetime, timezone
from time import sleep

import requests

from .geo import MILES_PER_METER

TIMEOUT = 15


class ProviderError(Exception):
    pass


def _get_json(url: str, params: dict, headers: dict | None = None, provider: str = "Provider"):
    for attempt in range(2):
        try:
            response = requests.get(url, params=params, headers=headers, timeout=TIMEOUT)
            response.raise_for_status()
            return response.json()
        except requests.HTTPError as exc:
            status = exc.response.status_code if exc.response is not None else None
            if attempt == 0 and status in (500, 502, 503, 504):
                sleep(0.5)
                continue
            if status == 429:
                raise ProviderError(f"{provider} rate limit reached (HTTP 429). Try again shortly.") from exc
            raise ProviderError(f"{provider} request failed (HTTP {status or 'unknown'}).") from exc
        except (requests.RequestException, ValueError) as exc:
            raise ProviderError(f"{provider} request failed: {type(exc).__name__}") from exc


def geocode_ors(query: str, key: str) -> dict:
    data = _get_json("https://api.heigit.org/pelias/v1/search", {"text": query, "size": 1}, {"Authorization": key}, provider="HeiGIT geocoding")
    if not data.get("features"):
        raise ProviderError(f"Location not found: {query}")
    item = data["features"][0]
    lon, lat = item["geometry"]["coordinates"]
    return {"label": item["properties"]["label"], "position": [lat, lon]}


def get_ors_routes(origin: dict, destination: dict, key: str) -> list[dict]:
    """HeiGIT's hosted alternative-route endpoint is limited to trips under 100 km."""
    body = {
        "coordinates": [[origin["position"][1], origin["position"][0]], [destination["position"][1], destination["position"][0]]],
        "alternative_routes": {"share_factor": 0.8, "target_count": 3, "weight_factor": 1.6},
        "instructions": False,
    }
    try:
        response = requests.post(
            "https://api.heigit.org/openrouteservice/v2/directions/driving-hgv/geojson",
            json=body,
            headers={"Authorization": key, "Content-Type": "application/json"},
            timeout=TIMEOUT,
        )
        if response.status_code >= 400:
            if response.status_code == 403:
                raise ProviderError("HeiGIT rejected the API key or its quota was reached.")
            message = response.json().get("error", {}).get("message", "")
            if "100000" in message or "100 km" in message.lower() or "maximum distance" in message.lower():
                raise ProviderError("HeiGIT alternative routes are limited to trips under 100 km (62 miles).")
            raise ProviderError(f"HeiGIT routing failed: {message or response.status_code}")
        data = response.json()
    except (requests.RequestException, ValueError) as exc:
        raise ProviderError(f"HeiGIT routing request failed: {type(exc).__name__}") from exc
    routes = []
    for index, feature in enumerate(data.get("features", [])):
        coordinates = feature["geometry"]["coordinates"]
        summary = feature["properties"]["summary"]
        routes.append({
            "id": f"route-{index + 1}", "name": f"Route {index + 1}",
            "distance_miles": round(summary["distance"] * MILES_PER_METER, 2),
            "duration_seconds": summary["duration"],
            "polyline": [[lat, lon] for lon, lat, *_ in coordinates],
        })
    if not routes:
        raise ProviderError("No truck route was returned for this trip.")
    return routes


def get_open_meteo_forecasts(positions: list[list[float]]) -> list[dict]:
    """Fetch five forecast days so late checkpoints on a 48-hour departure remain covered."""
    forecasts = []
    for start in range(0, len(positions), 20):
        batch = positions[start:start + 20]
        data = _get_json("https://api.open-meteo.com/v1/forecast", {
            "latitude": ",".join(str(point[0]) for point in batch),
            "longitude": ",".join(str(point[1]) for point in batch),
            "hourly": "wind_speed_10m,rain,showers,snowfall",
            "wind_speed_unit": "mph",
            "precipitation_unit": "inch",
            "timezone": "GMT",
            "forecast_days": 5,
        }, provider="Open-Meteo weather")
        forecasts.extend(data if isinstance(data, list) else [data])
    if len(forecasts) != len(positions):
        raise ProviderError("Weather provider returned an incomplete forecast.")
    return forecasts


def weather_at(forecast: dict, eta: datetime) -> dict:
    hourly = forecast.get("hourly", {})
    times = hourly.get("time", [])
    target = eta.astimezone(timezone.utc).replace(tzinfo=None)
    if not times:
        raise ProviderError("Weather forecast is missing hourly data.")
    first = datetime.fromisoformat(times[0])
    index = round((target - first).total_seconds() / 3600)
    if index < 0 or index >= len(times):
        raise ProviderError("Trip checkpoint lies outside the available weather forecast.")
    try:
        # Open-Meteo hourly snowfall is centimeters; convert to inches per hour.
        values = {"wind_mph": hourly["wind_speed_10m"][index], "rain_in_hr": hourly["rain"][index] + hourly["showers"][index], "snow_in_hr": hourly["snowfall"][index] / 2.54}
        if any(value is None for value in values.values()):
            raise ValueError("missing value")
        return {key: round(value, 2) for key, value in values.items()}
    except (KeyError, IndexError, TypeError, ValueError) as exc:
        raise ProviderError("Weather forecast is incomplete at a checkpoint.") from exc
