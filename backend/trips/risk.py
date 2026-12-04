from enum import IntEnum


class Risk(IntEnum):
    LOW = 0
    MODERATE = 1
    HIGH = 2
    SEVERE = 3
    NO_TRAVEL = 4


def classify_weather(wind_mph: float, rain_in_hr: float, snow_in_hr: float, load_weight_lb: float) -> dict:
    """Use the highest weather category, then apply the PDF's load overrides."""
    wind = Risk.NO_TRAVEL if wind_mph >= 55 else Risk.SEVERE if wind_mph >= 45 else Risk.HIGH if wind_mph >= 35 else Risk.MODERATE if wind_mph >= 25 else Risk.LOW
    rain = Risk.NO_TRAVEL if rain_in_hr > 1 else Risk.SEVERE if rain_in_hr >= .5 else Risk.HIGH if rain_in_hr >= .25 else Risk.MODERATE if rain_in_hr >= .1 else Risk.LOW
    snow = Risk.NO_TRAVEL if snow_in_hr > 3 else Risk.SEVERE if snow_in_hr >= 2 else Risk.HIGH if snow_in_hr >= 1 else Risk.MODERATE if snow_in_hr >= .5 else Risk.LOW
    if wind_mph >= 45 and load_weight_lb > 30000:
        wind = Risk.NO_TRAVEL
    elif wind_mph >= 35 and load_weight_lb > 40000:
        wind = max(wind, Risk.SEVERE)
    level = max(wind, rain, snow)
    drivers = [name for name, value in (("wind", wind), ("rain", rain), ("snow", snow)) if value == level]
    return {"level": level.name.lower().replace("_", "-"), "score": int(level), "drivers": drivers}


def summarize_route(checkpoints: list[dict], duration_seconds: float) -> dict:
    miles = {level.name.lower().replace("_", "-"): 0.0 for level in Risk}
    total = 0.0
    weighted = 0.0
    for index, checkpoint in enumerate(checkpoints):
        left = 0 if index == 0 else (checkpoints[index - 1]["mile"] + checkpoint["mile"]) / 2
        right = checkpoint["mile"] if index == len(checkpoints) - 1 else (checkpoint["mile"] + checkpoints[index + 1]["mile"]) / 2
        length = right - left
        level = Risk(checkpoint["risk"]["score"])
        miles[level.name.lower().replace("_", "-")] += length
        weighted += length * int(level)
        total += length
    return {
        "risk_miles": {key: round(value, 1) for key, value in miles.items()},
        "average_risk": round(weighted / total, 2) if total else 0,
        "duration_seconds": round(duration_seconds),
    }


def recommendation_key(summary: dict) -> tuple:
    miles = summary["risk_miles"]
    return (miles["no-travel"], miles["severe"], miles["high"], summary["average_risk"], summary["duration_seconds"])


def recommendation_reason(routes: list[dict]) -> str:
    ranked = sorted(routes, key=lambda route: recommendation_key(route["summary"]))
    if len(ranked) < 2:
        return "Only one route is available for this trip."

    best, next_best = ranked[:2]
    best_key = recommendation_key(best["summary"])
    next_key = recommendation_key(next_best["summary"])
    deciding_index = next((index for index, values in enumerate(zip(best_key, next_key)) if values[0] != values[1]), None)

    if deciding_index == 3:
        return (f"{best['name']} and {next_best['name']} tie on no-travel, Severe, and High-risk miles. "
                f"Lower average risk ({best_key[3]:.2f}/4 vs {next_key[3]:.2f}/4) wins before travel time.")
    if deciding_index == 4:
        return (f"{best['name']} and {next_best['name']} tie on weather risk. "
                f"{best['name']} has the shorter travel time.")
    if deciding_index is not None:
        label = ("no-travel", "Severe", "High-risk")[deciding_index]
        return (f"{best['name']} has fewer {label} miles than {next_best['name']} "
                f"({best_key[deciding_index]:g} vs {next_key[deciding_index]:g} mi).")
    return f"{best['name']} and {next_best['name']} tie on every ranking measure."
