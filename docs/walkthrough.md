# Spotter walkthrough script (about 7 minutes)

Recording target: [live app](https://spotter-web-rho.vercel.app). Keep the [GitHub repository](https://github.com/Malay5974/spotter-weather-routing) ready in another tab. The repository is private, so add the reviewer before sharing it.

## 0:00–0:45 — Problem and stack

"Spotter helps a truck driver compare routes using weather at the time the truck reaches each checkpoint. The frontend is React and TypeScript. Django handles routing, weather, risk scoring, and recommendation. HeiGIT provides HGV routes; Open-Meteo provides hourly forecasts."

Show the trip form and explain that load weight is used by the assessment's weather rules. It is not full vehicle weight.

## 0:45–2:00 — Plan a live trip

Use Seattle, WA to Tacoma, WA, departure about one hour from now, 32,000 lb, and 10-mile spacing. Click **Find safest route**. Point out the route count, distinct route shapes, checkpoint markers, and ETA list. The displayed weather will vary with the current forecast.

"The routing provider can return fewer than three alternatives for some trips. Its hosted alternative-route request limit is 100 km. The UI reports the number actually returned instead of inventing routes."

## 2:00–3:15 — Explain risk and recommendation

Point to severe and high-risk mile totals on the route cards, then open `backend/trips/risk.py`.

"Each checkpoint gets a wind, rain, and snow risk category. Load weight can raise wind risk. The highest category wins. Checkpoints own the road miles halfway to their neighbors. The recommendation minimizes no-travel miles first, then severe miles, high miles, average risk, and travel time."

Mention that ranking no-travel miles first is an explicit safety decision because the assessment does not specify its ordering.

For a deterministic Severe example, click **Try Severe sample** below the form. The illustrative Chicago–Detroit trip uses a 40,001 lb load and shows Severe checkpoints where wind is at least 35 mph. Point out the **SAMPLE TRIP** label, then use **Return to live trip** before continuing.

## 3:15–4:30 — Show checkpoint timing and weather

Open a checkpoint from the list. Point to its ETA, wind, rain, snow, and risk level. Open `backend/trips/service.py` and `backend/trips/providers.py`.

"The app estimates arrival time along each route and looks up the hourly forecast for that location and time. Open-Meteo snow is converted from centimeters to inches, and rain includes showers."

## 4:30–5:30 — Forecast heatmap

Move the slider from 0 to 24 to 48 hours and toggle the heatmap off and on.

"The overlay shows forecast risk along the route corridors at the selected time. It is separate from the checkpoint risk, which uses each checkpoint's estimated arrival time."

## 5:30–6:30 — Quality and deployment

Show `backend/trips/tests.py` and the GitHub Actions run. Mention boundary tests at 25/35/45/55 mph, rain and snow bands, load overrides, checkpoint positions, and route ranking. Show the live app and API health links in `README.md`.

## 6:30–7:00 — Limits and close

"The provider's HGV profile uses general truck restrictions, but the form only asks for load weight, so this prototype cannot validate every bridge or axle limit. ETAs are estimates without rest stops or live traffic. The sample mode is labeled and does not present fabricated data as live."

Close on the recommended route and its explanation.
