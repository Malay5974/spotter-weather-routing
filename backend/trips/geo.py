from math import asin, cos, radians, sin, sqrt

MILES_PER_METER = 0.000621371192
EARTH_MILES = 3958.7613


def distance_miles(a: tuple[float, float], b: tuple[float, float]) -> float:
    lat1, lon1, lat2, lon2 = map(radians, (a[0], a[1], b[0], b[1]))
    angle = 2 * asin(sqrt(sin((lat2 - lat1) / 2) ** 2 + cos(lat1) * cos(lat2) * sin((lon2 - lon1) / 2) ** 2))
    return EARTH_MILES * angle


def point_at_fraction(points: list[list[float]], fraction: float) -> list[float]:
    if fraction <= 0:
        return points[0]
    if fraction >= 1:
        return points[-1]
    lengths = [distance_miles(a, b) for a, b in zip(points, points[1:])]
    target = sum(lengths) * fraction
    distance = 0.0
    for index, length in enumerate(lengths):
        if distance + length >= target:
            part = (target - distance) / length if length else 0
            return [round(points[index][0] + (points[index + 1][0] - points[index][0]) * part, 6), round(points[index][1] + (points[index + 1][1] - points[index][1]) * part, 6)]
        distance += length
    return points[-1]


def checkpoints_for_route(route: dict, spacing_miles: int, departure_at) -> list[dict]:
    from datetime import timedelta

    distance = route["distance_miles"]
    positions = [0.0]
    positions.extend(float(i * spacing_miles) for i in range(1, int(distance // spacing_miles) + 1) if i * spacing_miles < distance)
    positions.append(distance)
    checkpoints = []
    for index, mile in enumerate(positions):
        fraction = mile / distance
        eta = departure_at + timedelta(seconds=route["duration_seconds"] * fraction)
        checkpoints.append({"id": f"{route['id']}-cp-{index}", "mile": round(mile, 2), "position": point_at_fraction(route["polyline"], fraction), "eta": eta.isoformat()})
    return checkpoints
