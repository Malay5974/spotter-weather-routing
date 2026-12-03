from datetime import datetime
from math import exp, sin

CHICAGO = {"label": "Chicago, Illinois", "position": [41.8781, -87.6298]}
DETROIT = {"label": "Detroit, Michigan", "position": [42.3314, -83.0458]}

# Sample geometries and weather are illustrative, never presented as live forecasts.
DEMO_ROUTES = [
    {"id": "route-1", "name": "I-94 via Kalamazoo", "distance_miles": 282.4, "duration_seconds": 16620,
     "polyline": [[41.8781,-87.6298],[41.7303,-87.5298],[41.5934,-87.3464],[41.556,-87.19],[41.61,-86.73],[41.76,-86.25],[42.105,-85.974],[42.292,-85.587],[42.369,-84.914],[42.286,-84.427],[42.291,-83.751],[42.3314,-83.0458]]},
    {"id": "route-2", "name": "I-196 via Grand Rapids", "distance_miles": 322.1, "duration_seconds": 18540,
     "polyline": [[41.8781,-87.6298],[41.75,-87.55],[41.64,-87.11],[41.71,-86.48],[42.02,-86.33],[42.29,-86.11],[42.52,-85.96],[42.963,-85.668],[42.86,-84.86],[42.733,-84.555],[42.54,-83.78],[42.3314,-83.0458]]},
    {"id": "route-3", "name": "I-80 via Toledo", "distance_miles": 354.7, "duration_seconds": 20520,
     "polyline": [[41.8781,-87.6298],[41.74,-87.53],[41.59,-87.35],[41.53,-86.91],[41.55,-86.31],[41.65,-85.98],[41.69,-85.32],[41.7,-84.82],[41.71,-84.11],[41.65,-83.54],[41.83,-83.57],[42.08,-83.27],[42.3314,-83.0458]]},
]


def demo_weather(position: list[float], at: datetime) -> dict:
    """Stable moving storm cells make the sample trip useful across departure times."""
    lat, lon = position
    hour = at.hour + at.minute / 60
    storm_center = -85.8 + .38 * sin(hour / 6)
    storm = exp(-((lon - storm_center) / .55) ** 2)
    northern = max(0, lat - 42.45)
    southern = max(0, 42.1 - lat)
    wind = 15 + 21 * storm + 9 * northern + 4 * sin((hour + lon) / 4)
    rain = max(0, .035 + .28 * storm + .09 * northern + .04 * sin((hour + lat) / 3))
    snow = max(0, .06 * northern + .02 * storm - .05 * southern)
    return {"wind_mph": round(max(0, wind), 2), "rain_in_hr": round(rain, 2), "snow_in_hr": round(snow, 2)}
