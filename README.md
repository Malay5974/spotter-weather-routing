# Spotter

Weather-aware truck route planning assessment. React + TypeScript frontend, Django API, HeiGIT openrouteservice heavy-goods-vehicle routing, Open-Meteo forecasts, and a Leaflet map.

**Live app:** [spotter-web-rho.vercel.app](https://spotter-web-rho.vercel.app) · **API health:** [spotter-api-ten.vercel.app/api/health/](https://spotter-api-ten.vercel.app/api/health/) · **Repository:** [Malay5974/spotter-weather-routing](https://github.com/Malay5974/spotter-weather-routing)

## What it does

- Accepts origin, destination, departure time, load weight, and 10/25/50-mile checkpoint spacing.
- Requests up to three HGV route alternatives from HeiGIT, then estimates arrival time at each checkpoint. All returned routes appear together on the map; selecting one on the map or in the sidebar highlights it and updates its checkpoints.
- Samples wind, rain, and snow at checkpoint ETAs. The map's heatmap slider shows risk across the route corridor for forecast hours 0–48.
- Applies the assessment's thresholds and load overrides, then recommends the route with the fewest no-travel, severe, and high-risk miles; lowest average risk and shortest duration break subsequent ties.
- Includes a **clearly labeled sample mode** for Chicago–Detroit when `ORS_API_KEY` is absent. Its routes and weather are illustrative, not live.
- On the hosted app, **Try Severe sample** loads the illustrative Chicago–Detroit trip with a 40,001 lb load. It bypasses the live routing provider so Severe risk can be tested reliably. The return button restores the regular trip form.

## Assessment deliverables

| PDF deliverable | Status |
| --- | --- |
| GitHub repository | This repository. Grant the reviewer access if it remains private. |
| Hosted application | [Open the live app](https://spotter-web-rho.vercel.app). |
| 5–10 minute Loom walkthrough | Record and share the Loom link with the submission. No recording is included in this repository. |

The app covers the PDF's trip inputs, route alternatives, 10/25/50-mile weather checkpoints, load-aware risk rules, route recommendation, map summaries, and 0–48 hour corridor forecast slider. HeiGIT can return fewer than three alternatives for some live trips; the interface shows the actual count.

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

To exercise Severe risk in the browser, click **Try Severe sample** below the trip form. Select a route showing Severe risk and inspect its Severe checkpoints; their locations vary with departure time. Changing the load to 40,000 lb and pressing **Find safest route** removes the `>40,000 lb` wind override. The sample is clearly labeled and never uses live route or weather data.

After changing any trip input, press **Find safest route** to recalculate the routes and risk scores. The forecast slider updates the overlay for the selected hour; it does not change the trip's departure time or checkpoint ETAs.

## Calculation choices

- The departure must be within the next 48 hours. The app uses hourly forecasts and the nearest forecast hour for each ETA.
- For every interval, checkpoint risk represents miles halfway to the neighboring checkpoints. This gives each sampled point an explicit risk-mile contribution.
- Wind, rain, and snow are classified independently; the highest level wins. Rain uses Open-Meteo `rain + showers`. Open-Meteo snowfall is converted from cm/hour to inches/hour.
- Risk classification uses the raw forecast values; weather figures are rounded only for display. Shared checkpoint coordinates are fetched and plotted once per location in the corridor heatmap, while each route keeps its own arrival-time risk score.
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
