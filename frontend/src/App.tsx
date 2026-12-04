import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { AlertTriangle, ArrowRightLeft, CalendarClock, Check, ChevronRight, CloudSun, Gauge, Layers3, MapPin, Navigation, Wind } from 'lucide-react'
import TripMap from './TripMap'
import type { Checkpoint, RiskLevel, Route, TripPlan } from './types'

const riskNames: Record<RiskLevel, string> = { low: 'Low', moderate: 'Moderate', high: 'High', severe: 'Severe', 'no-travel': 'No travel' }
const riskOrder: RiskLevel[] = ['low', 'moderate', 'high', 'severe', 'no-travel']

function dateInputValue(date: Date) {
  const local = new Date(date.getTime() - date.getTimezoneOffset() * 60000)
  return local.toISOString().slice(0, 16)
}

function formatDuration(seconds: number) {
  const totalMinutes = Math.round(seconds / 60)
  const hours = Math.floor(totalMinutes / 60)
  const minutes = totalMinutes % 60
  return `${hours}h ${minutes.toString().padStart(2, '0')}m`
}

function formatTime(iso: string) {
  return new Date(iso).toLocaleString([], { weekday: 'short', hour: 'numeric', minute: '2-digit' })
}

function formatWeather(value: number) {
  return Number(value.toFixed(3))
}

function dominantRisk(route: Route): RiskLevel {
  const miles = route.summary.risk_miles
  return riskOrder.slice().reverse().find(level => miles[level] > 0) ?? 'low'
}

const initialDeparture = dateInputValue(new Date(Date.now() + 60 * 60 * 1000))
type TripInput = { origin: string; destination: string; departure: string; load: string; spacing: number; scenario?: 'severe-sample' }

function tripKey(input: TripInput) {
  return JSON.stringify([input.origin.trim(), input.destination.trim(), input.departure, input.load, input.spacing, input.scenario ?? null])
}

export default function App() {
  const [origin, setOrigin] = useState('Chicago, IL')
  const [destination, setDestination] = useState('Detroit, MI')
  const [departure, setDeparture] = useState(initialDeparture)
  const [load, setLoad] = useState('32000')
  const [spacing, setSpacing] = useState(25)
  const [storedPlan, setStoredPlan] = useState<TripPlan | null>(null)
  const [planKey, setPlanKey] = useState('')
  const [selectedRouteId, setSelectedRouteId] = useState('')
  const [selectedCheckpointId, setSelectedCheckpointId] = useState<string | null>(null)
  const [heatHour, setHeatHour] = useState(0)
  const [showHeat, setShowHeat] = useState(true)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [mode, setMode] = useState<'sample' | 'live' | 'loading'>('loading')
  const [sampleScenario, setSampleScenario] = useState(false)
  const lastPlanRef = useRef<{ key: string; result: TripPlan; fetchedAt: number } | null>(null)
  const activeRequestRef = useRef<string | null>(null)
  const locationsEditedRef = useRef(false)
  const formKey = tripKey({ origin, destination, departure, load, spacing, scenario: sampleScenario ? 'severe-sample' : undefined })
  const formKeyRef = useRef(formKey)
  formKeyRef.current = formKey
  const plan = planKey === formKey ? storedPlan : null

  const selectRoute = useCallback((routeId: string) => {
    setSelectedRouteId(routeId)
    setSelectedCheckpointId(null)
  }, [])

  async function requestTrip(input: TripInput) {
    const key = tripKey(input)
    if (activeRequestRef.current === key) return
    const cached = lastPlanRef.current
    if (cached?.key === key && Date.now() - cached.fetchedAt < 30_000) {
      activeRequestRef.current = null
      setLoading(false)
      setStoredPlan(cached.result)
      setPlanKey(key)
      setSelectedRouteId(cached.result.recommended_route_id)
      setSelectedCheckpointId(null)
      setHeatHour(0)
      setError('')
      return
    }
    activeRequestRef.current = key
    setLoading(true)
    setError('')
    try {
      const response = await fetch(`${import.meta.env.VITE_API_BASE_URL ?? ''}/api/trips/plan/`, {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ origin: input.origin, destination: input.destination, departure_at: new Date(input.departure).toISOString(), load_weight_lb: Number(input.load), spacing_miles: input.spacing, scenario: input.scenario }),
      })
      const data = await response.json()
      if (!response.ok) throw new Error(data.error || 'Unable to plan this trip.')
      if (activeRequestRef.current !== key || formKeyRef.current !== key) return
      const result = data as TripPlan
      lastPlanRef.current = { key, result, fetchedAt: Date.now() }
      setStoredPlan(result)
      setPlanKey(key)
      setSelectedRouteId(result.recommended_route_id)
      setSelectedCheckpointId(null)
      setHeatHour(0)
    } catch (cause) {
      if (activeRequestRef.current === key && formKeyRef.current === key) {
        setError(cause instanceof Error ? cause.message : 'Unable to plan this trip.')
      }
    } finally {
      if (activeRequestRef.current === key) {
        activeRequestRef.current = null
        setLoading(false)
      }
    }
  }

  function submitTrip(event: React.FormEvent) {
    event.preventDefault()
    void requestTrip({ origin, destination, departure, load, spacing, scenario: sampleScenario ? 'severe-sample' : undefined })
  }

  function loadSevereSample() {
    const sampleDeparture = dateInputValue(new Date(Date.now() + 60 * 60 * 1000))
    setOrigin('Chicago, IL')
    setDestination('Detroit, MI')
    setDeparture(sampleDeparture)
    setLoad('40001')
    setSpacing(25)
    setSampleScenario(true)
    locationsEditedRef.current = true
    setStoredPlan(null)
    void requestTrip({ origin: 'Chicago, IL', destination: 'Detroit, MI', departure: sampleDeparture, load: '40001', spacing: 25, scenario: 'severe-sample' })
  }

  function exitSevereSample() {
    setSampleScenario(false)
    setOrigin(mode === 'live' ? 'Seattle, WA' : 'Chicago, IL')
    setDestination(mode === 'live' ? 'Tacoma, WA' : 'Detroit, MI')
    setDeparture(dateInputValue(new Date(Date.now() + 60 * 60 * 1000)))
    setLoad('32000')
    setSpacing(25)
    locationsEditedRef.current = true
    setStoredPlan(null)
    setError('')
  }

  useEffect(() => {
    fetch(`${import.meta.env.VITE_API_BASE_URL ?? ''}/api/health/`)
      .then(response => response.json())
      .then(data => {
        setMode(data.mode === 'live' ? 'live' : 'sample')
        if (data.mode === 'live' && !locationsEditedRef.current) { setOrigin('Seattle, WA'); setDestination('Tacoma, WA') }
      })
      .catch(() => setError('The API is unavailable. Start the Django server and reload the page.'))
  }, [])

  const selectedRoute = useMemo(() => plan?.routes.find(route => route.id === selectedRouteId) ?? plan?.routes[0], [plan, selectedRouteId])
  const selectedCheckpoint = selectedRoute?.checkpoints.find(point => point.id === selectedCheckpointId) ?? null
  const heatTime = plan ? new Date(new Date(plan.forecast_start).getTime() + heatHour * 3600000) : null
  const forecast = plan?.forecast_summary?.[heatHour]
  const forecastPointCount = forecast?.risk_counts.reduce((total, count) => total + count, 0) ?? 0
  const elevatedPointCount = forecastPointCount - (forecast?.risk_counts[0] ?? 0)

  return <div className="app-shell">
    <header className="topbar">
      <div className="brand"><span className="brand-icon"><Navigation size={19} strokeWidth={2.6} /></span><span>spotter<span className="brand-dot">.</span></span></div>
      <div className="topbar-center">WEATHER-AWARE TRUCK ROUTING</div>
      <div className="topbar-right"><span className="live-dot" />{sampleScenario || plan?.mode === 'sample' ? 'SAMPLE TRIP' : mode === 'live' ? 'LIVE FORECAST' : mode === 'sample' ? 'SAMPLE TRIP' : 'CONNECTING'}</div>
    </header>

    <main className="workspace">
      <aside className="sidebar">
        <div className="sidebar-scroll">
          <div className="eyebrow">PLAN YOUR DRIVE <span>01 / 03</span></div>
          <h1>A safer way<br />to get there<span>.</span></h1>
          <p className="intro">Compare routes through the weather ahead, before you put a truck on the road.</p>

          <form onSubmit={submitTrip} className="trip-form">
            <div className="form-section-title"><MapPin size={16} /> YOUR TRIP</div>
            <label className="field-label" htmlFor="origin">Origin</label>
            <div className="input-wrap"><span className="location-dot start" /><input id="origin" value={origin} onChange={event => { locationsEditedRef.current = true; setOrigin(event.target.value) }} disabled={sampleScenario} required /></div>
            <button className="swap-button" type="button" aria-label="Swap origin and destination" disabled={sampleScenario} onClick={() => { locationsEditedRef.current = true; setOrigin(destination); setDestination(origin) }}><ArrowRightLeft size={15} /></button>
            <label className="field-label" htmlFor="destination">Destination</label>
            <div className="input-wrap"><span className="location-dot end" /><input id="destination" value={destination} onChange={event => { locationsEditedRef.current = true; setDestination(event.target.value) }} disabled={sampleScenario} required /></div>

            <div className="form-row">
              <div><label className="field-label" htmlFor="departure">Departure</label><div className="input-wrap"><CalendarClock size={16} className="input-icon" /><input id="departure" type="datetime-local" value={departure} onChange={event => setDeparture(event.target.value)} required /></div></div>
              <div><label className="field-label" htmlFor="load">Load weight <span>lb</span></label><div className="input-wrap"><input id="load" type="number" min="0" max="100000" step="1" value={load} onChange={event => setLoad(event.target.value)} required /></div></div>
            </div>

            <div className="spacing-row"><span>Weather checkpoints</span><div className="segmented" role="group" aria-label="Checkpoint spacing">{[10, 25, 50].map(value => <button key={value} type="button" className={spacing === value ? 'active' : ''} onClick={() => setSpacing(value)}>{value} mi</button>)}</div></div>
            <button className="submit-button" type="submit" disabled={loading}>{loading ? 'Checking routes…' : 'Find safest route'}<ChevronRight size={18} /></button>
            <div className="sample-option">
              <button type="button" disabled={loading} onClick={sampleScenario ? exitSevereSample : loadSevereSample}>{sampleScenario ? mode === 'live' ? 'Return to live trip' : 'Return to regular sample' : 'Try Severe sample'}</button>
              <span>{sampleScenario ? 'Illustrative Chicago–Detroit routes and weather. Change load or departure and press Find to compare.' : 'See an illustrative Severe-risk checkpoint without relying on live weather.'}</span>
            </div>
            {error && <div className="error-message" role="alert"><AlertTriangle size={16} />{error}</div>}
          </form>

          {plan && <section className="results">
            <div className="results-header"><div><div className="eyebrow">YOUR OPTIONS <span>02 / 03</span></div><h2>Routes compared</h2></div><span className="route-count">{plan.routes.length} routes</span></div>
            {plan.routes.length < 3 && <p className="route-note">The routing provider found {plan.routes.length} distinct {plan.routes.length === 1 ? 'route' : 'routes'} for this trip.</p>}
            <p className="ranking-note">Recommended by fewest no-travel, severe, and high-risk miles; then average risk (0 Low to 4 No travel, weighted by miles) and travel time.</p>
            <p className="recommendation-reason">{plan.recommendation_reason}</p>
            <div className="route-list">{plan.routes.map(route => {
              const active = route.id === selectedRouteId
              const best = route.id === plan.recommended_route_id
              const risk = dominantRisk(route)
              return <button type="button" key={route.id} aria-pressed={active} className={`route-card ${active ? 'selected' : ''}`} onClick={() => selectRoute(route.id)}>
                <div className="route-card-top"><span className="route-name">{route.name}</span>{best && <span className="best-badge"><Check size={12} /> BEST ROUTE</span>}</div>
                <div className="route-metrics"><strong>{formatDuration(route.duration_seconds)}</strong><span>{Math.round(route.distance_miles)} mi</span><span className={`risk-tag risk-${risk}`}>{riskNames[risk]}</span></div>
                <div className="route-bottom"><span>{route.summary.risk_miles['no-travel'] > 0 ? `${route.summary.risk_miles['no-travel']} no-travel mi · ` : ''}{route.summary.risk_miles['severe']} severe mi · {route.summary.risk_miles['high']} high mi · avg {route.summary.average_risk.toFixed(2)}/4</span><ChevronRight size={16} /></div>
              </button>
            })}</div>
            {selectedRoute && <div className="checkpoint-list-section">
              <div className="checkpoint-list-heading"><span>CHECKPOINTS · {selectedRoute.name}</span><span>{selectedRoute.checkpoints.length}</span></div>
              <div className="checkpoint-list">{selectedRoute.checkpoints.map(checkpoint => <button
                key={checkpoint.id}
                type="button"
                className={checkpoint.id === selectedCheckpointId ? 'active' : ''}
                onClick={() => setSelectedCheckpointId(checkpoint.id)}
              ><span>MILE {Math.round(checkpoint.mile)}</span><strong>{formatTime(checkpoint.eta)}</strong><span className={`risk-tag risk-${checkpoint.risk.level}`}>{riskNames[checkpoint.risk.level]}</span></button>)}</div>
            </div>}
          </section>}
          {!plan && <div className="side-hint"><CloudSun size={20} /><span>Weather is checked at the time you are expected to reach each point, not just at departure.</span></div>}
        </div>
      </aside>

      <section className="map-pane">
        {plan ? <>
          <TripMap plan={plan} selectedRouteId={selectedRouteId} selectedCheckpointId={selectedCheckpointId} heatHour={heatHour} showHeat={showHeat} onSelectRoute={selectRoute} onSelectCheckpoint={setSelectedCheckpointId} />
          <div className="map-top-left"><span className="map-kicker">TRIP OVERVIEW</span><strong>{plan.origin.label} <span>→</span> {plan.destination.label}</strong><small>{formatTime(plan.departure_at)} departure · {Math.round(plan.load_weight_lb).toLocaleString()} lb load</small></div>
          <button className={`heat-toggle ${showHeat ? 'on' : ''}`} type="button" onClick={() => setShowHeat(!showHeat)}><Layers3 size={16} /> Weather heatmap <span>{showHeat ? 'ON' : 'OFF'}</span></button>
          {selectedCheckpoint && <CheckpointPopup checkpoint={selectedCheckpoint} onClose={() => setSelectedCheckpointId(null)} />}
          <div className="forecast-panel">
            <div className="forecast-heading"><div><span className="map-kicker">FORECAST TIMELINE</span><strong>{heatTime?.toLocaleString([], { weekday: 'short', month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit' })}</strong></div><span>+{heatHour} HOURS</span></div>
            <div className="slider-row"><span>NOW</span><input aria-label="Forecast hour" type="range" min="0" max="48" value={heatHour} onChange={event => setHeatHour(Number(event.target.value))} /><span>48H</span></div>
            <div className="forecast-legend"><span>LOW RISK</span><div className="legend-gradient" /><span>NO TRAVEL</span></div>
            {forecast && <div className="forecast-details" aria-live="polite">
              <strong>{elevatedPointCount === 0 ? `All ${forecastPointCount} sampled points remain Low` : `${elevatedPointCount} of ${forecastPointCount} sampled points have elevated risk`}</strong>
              <span>Peak wind {formatWeather(forecast.peak_wind_mph)} mph · rain {formatWeather(forecast.peak_rain_in_hr)} in/hr · snow {formatWeather(forecast.peak_snow_in_hr)} in/hr</span>
            </div>}
            <p className="forecast-help">Slider updates the forecast overlay. Route scores use arrival times; change trip details and press Find safest route to recalculate.</p>
          </div>
          <div className="map-notice">{plan.mode === 'sample' ? 'SAMPLE DATA' : 'LIVE DATA'} · {plan.notice}</div>
        </> : <div className="empty-map"><div className="empty-grid" /><div className="empty-content"><span className="empty-icon"><Navigation size={28} /></span><span className="eyebrow">YOUR ROUTE, RECONSIDERED</span><h2>The road ahead,<br />made clearer.</h2><p>Enter your trip details to compare truck routes against the weather waiting along each one.</p><div className="empty-features"><span><Wind size={15} /> Wind & precipitation</span><span><Gauge size={15} /> Load-aware risk</span><span><MapPin size={15} /> Arrival-time forecasts</span></div></div></div>}
      </section>
    </main>
  </div>
}

function CheckpointPopup({ checkpoint, onClose }: { checkpoint: Checkpoint; onClose: () => void }) {
  return <div className="checkpoint-popup"><button className="popup-close" onClick={onClose} aria-label="Close checkpoint">×</button><span className="map-kicker">CHECKPOINT · MILE {Math.round(checkpoint.mile)}</span><div className="checkpoint-heading"><strong>{formatTime(checkpoint.eta)}</strong><span className={`risk-tag risk-${checkpoint.risk.level}`}>{riskNames[checkpoint.risk.level]}</span></div><div className="checkpoint-stats"><div><Wind size={15} /><span>Wind</span><strong>{formatWeather(checkpoint.weather.wind_mph)} mph</strong></div><div><CloudSun size={15} /><span>Rain</span><strong>{formatWeather(checkpoint.weather.rain_in_hr)} in/hr</strong></div><div><CloudSun size={15} /><span>Snow</span><strong>{formatWeather(checkpoint.weather.snow_in_hr)} in/hr</strong></div></div><small>{checkpoint.risk.score === 0 ? 'No elevated weather risk at estimated arrival.' : `Risk driven by ${checkpoint.risk.drivers.join(' & ')} at estimated arrival.`}</small></div>
}
