import json
import os
from datetime import datetime, timedelta, timezone

from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt

from .providers import ProviderError
from .service import plan_trip as calculate_trip


def health(request):
    return JsonResponse({"status": "ok", "mode": "live" if os.getenv("ORS_API_KEY") else "sample"})


@csrf_exempt
def plan_trip_view(request):
    if request.method != "POST":
        return JsonResponse({"error": "Use POST."}, status=405)
    try:
        data = json.loads(request.body)
        origin = str(data["origin"]).strip()
        destination = str(data["destination"]).strip()
        if not origin or not destination or len(origin) > 200 or len(destination) > 200:
            raise ValueError("Enter an origin and destination under 200 characters each.")
        departure = datetime.fromisoformat(data["departure_at"].replace("Z", "+00:00"))
        if departure.tzinfo is None:
            raise ValueError("Departure time must include a timezone.")
        now = datetime.now(timezone.utc)
        if departure < now - timedelta(minutes=5) or departure > now + timedelta(hours=48):
            raise ValueError("Departure must be within the next 48 hours.")
        load = float(data["load_weight_lb"])
        if not 0 <= load <= 100000:
            raise ValueError("Load weight must be between 0 and 100,000 lb.")
        spacing = int(data["spacing_miles"])
        if spacing not in (10, 25, 50):
            raise ValueError("Checkpoint spacing must be 10, 25, or 50 miles.")
        scenario = data.get("scenario")
        if scenario not in (None, "severe-sample"):
            raise ValueError("Unknown test scenario.")
        return JsonResponse(calculate_trip(origin, destination, departure, load, spacing, scenario=scenario))
    except (KeyError, TypeError, json.JSONDecodeError, OverflowError) as exc:
        return JsonResponse({"error": "Invalid trip request."}, status=400)
    except ValueError as exc:
        return JsonResponse({"error": str(exc)}, status=400)
    except ProviderError as exc:
        return JsonResponse({"error": str(exc)}, status=502)


plan_trip = plan_trip_view
