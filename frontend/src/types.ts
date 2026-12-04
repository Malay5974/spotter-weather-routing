export type RiskLevel = 'low' | 'moderate' | 'high' | 'severe' | 'no-travel'
export type Position = [number, number]

export interface Checkpoint {
  id: string
  mile: number
  position: Position
  eta: string
  weather: { wind_mph: number; rain_in_hr: number; snow_in_hr: number }
  risk: { level: RiskLevel; score: number; drivers: string[] }
}

export interface Route {
  id: string
  name: string
  distance_miles: number
  duration_seconds: number
  polyline: Position[]
  checkpoints: Checkpoint[]
  summary: { risk_miles: Record<RiskLevel, number>; average_risk: number; duration_seconds: number }
}

export interface TripPlan {
  mode: 'sample' | 'live'
  origin: { label: string; position: Position }
  destination: { label: string; position: Position }
  departure_at: string
  spacing_miles: number
  load_weight_lb: number
  forecast_start: string
  routes: Route[]
  recommended_route_id: string
  recommendation_reason: string
  heatmap: { position: Position; levels: number[] }[]
  forecast_summary: { risk_counts: number[]; peak_wind_mph: number; peak_rain_in_hr: number; peak_snow_in_hr: number }[]
  notice: string
}
