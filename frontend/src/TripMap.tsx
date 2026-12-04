import { memo, useCallback, useEffect, useMemo, useRef } from 'react'
import L from 'leaflet'
import 'leaflet.heat'
import { CircleMarker, MapContainer, Polyline, TileLayer, Tooltip, useMap } from 'react-leaflet'
import type { Checkpoint, TripPlan, Position, RiskLevel } from './types'

type HeatLayerInstance = L.Layer & { setLatLngs: (points: [number, number, number][]) => void; _frame?: number | null }
const heatLeaflet = L as typeof L & { heatLayer: (points: [number, number, number][], options: Record<string, unknown>) => HeatLayerInstance }

const colors: Record<RiskLevel, string> = {
  low: '#56b892', moderate: '#f3be59', high: '#fa8e57', severe: '#e95b64', 'no-travel': '#ae344d',
}
const checkpointStyles: Record<RiskLevel, L.PathOptions> = {
  low: { color: '#0d1923', weight: 2, fillColor: colors.low, fillOpacity: 1 },
  moderate: { color: '#0d1923', weight: 2, fillColor: colors.moderate, fillOpacity: 1 },
  high: { color: '#0d1923', weight: 2, fillColor: colors.high, fillOpacity: 1 },
  severe: { color: '#0d1923', weight: 2, fillColor: colors.severe, fillOpacity: 1 },
  'no-travel': { color: '#0d1923', weight: 2, fillColor: colors['no-travel'], fillOpacity: 1 },
}
const selectedRouteColor = '#1557a6'
const unselectedRouteColor = '#90c5ee'
const selectedRouteStyle: L.PathOptions = { color: selectedRouteColor, weight: 7, opacity: 1, className: 'route-path' }
const unselectedRouteStyle: L.PathOptions = { color: unselectedRouteColor, weight: 5, opacity: 1, className: 'route-path' }

function FitRoutes({ plan }: { plan: TripPlan }) {
  const map = useMap()
  useEffect(() => {
    const bounds = L.latLngBounds(plan.routes.flatMap(route => route.polyline))
    if (bounds.isValid()) map.fitBounds(bounds, { padding: [38, 38] })
  }, [map, plan])
  return null
}

function HeatLayer({ plan, hour }: { plan: TripPlan; hour: number }) {
  const map = useMap()
  const layerRef = useRef<HeatLayerInstance | null>(null)
  useEffect(() => {
    const layer = heatLeaflet.heatLayer([], {
      radius: 31, blur: 24, maxZoom: 11, minOpacity: .42,
      gradient: { 0: '#70d5a8', .25: '#a6d989', .5: '#f6ce68', .75: '#f38c5d', 1: '#dc4d64' },
    }).addTo(map)
    layerRef.current = layer
    return () => {
      if (layer._frame != null) L.Util.cancelAnimFrame(layer._frame)
      map.removeLayer(layer)
      layerRef.current = null
    }
  }, [map, plan])
  useEffect(() => {
    layerRef.current?.setLatLngs(plan.heatmap.map(point => [point.position[0], point.position[1], Math.max(.08, point.levels[hour] / 4)]))
  }, [plan, hour])
  return null
}

const CheckpointMarker = memo(function CheckpointMarker({ checkpoint, selected, onSelectCheckpoint }: { checkpoint: Checkpoint; selected: boolean; onSelectCheckpoint: (id: string) => void }) {
  const handleClick = useCallback(() => onSelectCheckpoint(checkpoint.id), [onSelectCheckpoint, checkpoint.id])
  const eventHandlers = useMemo(() => ({ click: handleClick }), [handleClick])
  return <CircleMarker
    center={checkpoint.position}
    radius={selected ? 8 : 5}
    pathOptions={checkpointStyles[checkpoint.risk.level]}
    eventHandlers={eventHandlers}
  >
    <Tooltip direction="top" opacity={1}>
      <strong>Mile {Math.round(checkpoint.mile)} · {checkpoint.risk.level.replace('-', ' ')}</strong><br />
      {new Date(checkpoint.eta).toLocaleString([], { weekday: 'short', hour: 'numeric', minute: '2-digit' })}
    </Tooltip>
  </CircleMarker>
})

const RouteLine = memo(function RouteLine({ route, selected, onSelectRoute }: { route: TripPlan['routes'][number]; selected: boolean; onSelectRoute: (id: string) => void }) {
  const lineRef = useRef<L.Polyline | null>(null)
  const handleClick = useCallback(() => onSelectRoute(route.id), [onSelectRoute, route.id])
  const eventHandlers = useMemo(() => ({ click: handleClick }), [handleClick])

  useEffect(() => {
    if (selected) lineRef.current?.bringToFront()
  }, [selected])

  return <Polyline
    ref={lineRef}
    positions={route.polyline}
    pathOptions={selected ? selectedRouteStyle : unselectedRouteStyle}
    eventHandlers={eventHandlers}
  />
})

export default function TripMap({ plan, selectedRouteId, selectedCheckpointId, heatHour, showHeat, onSelectRoute, onSelectCheckpoint }: {
  plan: TripPlan
  selectedRouteId: string
  selectedCheckpointId: string | null
  heatHour: number
  showHeat: boolean
  onSelectRoute: (id: string) => void
  onSelectCheckpoint: (id: string) => void
}) {
  const selectedRoute = plan.routes.find(route => route.id === selectedRouteId) ?? plan.routes[0]
  return <MapContainer className="map" center={plan.origin.position} zoom={7} zoomControl={false} scrollWheelZoom wheelDebounceTime={80}>
    <TileLayer
      attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
      url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
      maxZoom={18}
      updateWhenZooming={false}
    />
    <FitRoutes plan={plan} />
    {showHeat && <HeatLayer plan={plan} hour={heatHour} />}
    {plan.routes.map(route => <RouteLine
      key={route.id}
      route={route}
      selected={route.id === selectedRoute.id}
      onSelectRoute={onSelectRoute}
    />)}
    <CircleMarker center={plan.origin.position as Position} radius={9} pathOptions={{ color: '#fff', weight: 3, fillColor: '#213c4b', fillOpacity: 1 }}><Tooltip permanent direction="top">Start</Tooltip></CircleMarker>
    <CircleMarker center={plan.destination.position as Position} radius={9} pathOptions={{ color: '#fff', weight: 3, fillColor: '#213c4b', fillOpacity: 1 }}><Tooltip permanent direction="top">Finish</Tooltip></CircleMarker>
    {selectedRoute.checkpoints.slice(1, -1).map(checkpoint => <CheckpointMarker
      key={checkpoint.id}
      checkpoint={checkpoint}
      selected={checkpoint.id === selectedCheckpointId}
      onSelectCheckpoint={onSelectCheckpoint}
    />)}
  </MapContainer>
}
