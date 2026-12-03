from django.urls import path
from trips.views import health, plan_trip

urlpatterns = [path("api/health/", health), path("api/trips/plan/", plan_trip)]
