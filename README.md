# Spotter

Weather-aware truck route planning assessment. React + TypeScript frontend, Django API, HeiGIT openrouteservice heavy-goods-vehicle routing, Open-Meteo forecasts, and a Leaflet map.

## What it does

- Accepts origin, destination, departure time, load weight, and 10/25/50-mile checkpoint spacing.
- Requests up to three HGV route alternatives from HeiGIT, then estimates arrival time at each checkpoint.
- Samples wind, rain, and snow at checkpoint ETAs. The map's heatmap slider shows risk across the route corridor for forecast hours 0–48.
- Applies the assessment's thresholds and load overrides, then recommends the route with the fewest no-travel, severe, and high-risk miles; lowest average risk and shortest duration break subsequent ties.
- Includes a **clearly labeled sample mode** for Chicago–Detroit when `ORS_API_KEY` is absent. Its routes and weather are illustrative, not live.

## Run locally

Requires Python 3.13+ and Node 20+.

```bash
python3 -m venv .venv
.venv/bin/pip install -r backend/requirements.txt
cd backend
../.venv/bin/python manage.py runserver 127.0.0.1:8000
```

In a second terminal:

```bash
cd frontend
npm ci
npm run dev
```

Open `http://localhost:5173`. For **live routes**, create a personal API key at [HeiGIT](https://account.heigit.org/) and set `ORS_API_KEY` in the Django process environment. Keep the key on the server; never put it in a `VITE_` variable. The sample mode needs no key.

## Test and build

```bash
cd backend && ../.venv/bin/python manage.py test
cd frontend && npm run build
```

`POST /api/trips/plan/` accepts JSON:

```json
{
  "origin": "Seattle, WA",
  "destination": "Tacoma, WA",
  "departure_at": "2026-12-04T09:00:00-08:00",
  "load_weight_lb": 32000,
  "spacing_miles": 10
}
```

`GET /api/health/` reports `sample` or `live` mode.

## Calculation choices

- The departure must be within the next 48 hours. The app uses hourly forecasts and the nearest forecast hour for each ETA.
- For every interval, checkpoint risk represents miles halfway to the neighboring checkpoints. This gives each sampled point an explicit risk-mile contribution.
- Wind, rain, and snow are classified independently; the highest level wins. Rain uses Open-Meteo `rain + showers`. Open-Meteo snowfall is converted from cm/hour to inches/hour.
- Threshold boundaries are inclusive at the start of a new band, except the PDF's `>1.00 in/hr` rain and `>3.0 in/hr` snow no-travel boundaries.
- No-travel miles rank ahead of the PDF's severe/high/average/duration tie-breakers. This safety choice is explicit because the PDF does not specify how to rank no-travel routes.
- Load weight changes weather risk. It is **not** the truck's total weight, axle load, or dimensions, so the app does not claim to validate every road or bridge weight restriction.
- HeiGIT supplies estimated route durations; checkpoint ETAs are proportionally distributed by route distance. The app does not include rest stops, live traffic, or departure-time-aware routing.

## Provider and display limits

- HeiGIT's hosted API limits alternative-route requests to 100 km. It may return fewer than three distinct routes, and the UI states that clearly. [Hosted limits](https://giscience.github.io/openrouteservice/hosted-api-restrictions)
- The heatmap covers points on the returned route corridors, not a complete regional weather raster.
- Weather forecasts are estimates. This is a route comparison prototype, not a driving safety guarantee.
- The sample trip's polylines are illustrative. Live mode uses HeiGIT route geometry.

## Deployment

This repository is configured as two Vercel projects from the same `main` branch: `spotter-api` with root directory `backend/` (Django), and `spotter-web` with root directory `frontend/` (Vite). A `render.yaml` is also included if the API needs to move to Render. Set:

| Location | Variable | Value |
| --- | --- | --- |
| API host | `ORS_API_KEY` | Personal HeiGIT key, server-side only |
| API host | `DJANGO_SECRET_KEY` | Long random secret |
| API host | `CORS_ALLOWED_ORIGINS` | Exact frontend origin, e.g. `https://your-app.vercel.app` |
| API host | `DJANGO_ALLOWED_HOSTS` | `.vercel.app` for Vercel, or `.onrender.com` for Render |
| Frontend host | `VITE_API_BASE_URL` | API origin, e.g. `https://your-api.vercel.app` |

Environment changes require a new deployment. After deployment, check `/api/health/`, submit a nearby trip such as Seattle–Tacoma, inspect the three routes, move the forecast slider, and open a checkpoint. Rotate any API key that has been shared in chat.

Use the public production aliases for cross-origin API calls. Team-scoped Vercel deployment aliases can require Vercel Authentication and return an SSO redirect before Django sees the request.

## Walkthrough outline (5–10 minutes)

1. Show the form and explain checkpoint spacing and load weight.
2. Plan a nearby live trip and compare the route cards, map, ETAs, and risk miles.
3. Open checkpoints, move the 0–48 hour slider, and explain the heatmap.
4. Show one threshold test and the route ranking code.
5. Explain the 100 km alternatives limit, sample mode, and deployment setup.
