import { useEffect, useRef } from 'react'
import L from 'leaflet'
import 'leaflet/dist/leaflet.css'
import markerIcon2x from 'leaflet/dist/images/marker-icon-2x.png'
import markerIcon from 'leaflet/dist/images/marker-icon.png'
import markerShadow from 'leaflet/dist/images/marker-shadow.png'

delete L.Icon.Default.prototype._getIconUrl
L.Icon.Default.mergeOptions({
  iconRetinaUrl: markerIcon2x,
  iconUrl: markerIcon,
  shadowUrl: markerShadow,
})

export default function AnomalyMap({ anomalies, onDispatch }) {
  const mapRef = useRef(null)
  const map = useRef(null)

  useEffect(() => {
    if (!mapRef.current) return

    // Initialize map
    map.current = L.map(mapRef.current).setView([23.082, 72.683], 13)
    
    L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
      attribution: '© OpenStreetMap contributors',
      maxZoom: 19
    }).addTo(map.current)

    return () => {
      map.current?.remove()
    }
  }, [])

  useEffect(() => {
    if (!map.current || !anomalies) return

    // Clear existing markers
    map.current.eachLayer((layer) => {
      if (layer instanceof L.Marker) {
        layer.remove()
      }
    })

    // Add anomaly markers
    anomalies.forEach((anomaly) => {
      const color = 
        anomaly.nrw_type === 'burst' ? '#dc2626' :
        anomaly.nrw_type === 'seepage' ? '#eab308' :
        '#ea580c'

      const marker = L.circleMarker(
        [anomaly.latitude, anomaly.longitude],
        {
          radius: 8,
          fillColor: color,
          color: '#000',
          weight: 2,
          opacity: 1,
          fillOpacity: 0.8
        }
      ).addTo(map.current)

      marker.bindPopup(`
        <div class="w-40">
          <h3 class="font-bold">${anomaly.nrw_type?.toUpperCase()}</h3>
          <p class="text-sm">${anomaly.segment_id}</p>
          <p class="text-sm">Loss: ${anomaly.estimated_loss_lpd} L/day</p>
          <button class="mt-2 bg-blue-600 text-white px-2 py-1 rounded text-sm"
            onclick="console.log('Dispatch ${anomaly.id}')">
            Dispatch
          </button>
        </div>
      `)
    })
  }, [anomalies])

  return <div ref={mapRef} className="w-full h-96 rounded-lg shadow"></div>
}