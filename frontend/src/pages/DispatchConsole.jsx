import { useState, useEffect } from 'react'
import axios from 'axios'

const API = import.meta.env.VITE_API_URL || 'http://localhost:8000/api'

export default function DispatchConsole() {
  const [anomalies, setAnomalies] = useState([])
  const [selectedAnomaly, setSelectedAnomaly] = useState(null)
  const [crewId, setCrewId] = useState('')
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    fetchAnomalies()
  }, [])

  const authHeaders = () => ({
    headers: { Authorization: `Bearer ${localStorage.getItem('access_token')}` },
  })

  const fetchAnomalies = async () => {
    try {
      const res = await axios.get(`${API}/anomalies`, authHeaders())
      setAnomalies(res.data.anomalies || [])
    } catch (err) {
      console.error('Error fetching anomalies:', err)
    } finally {
      setLoading(false)
    }
  }

  const handleDispatch = async (anomalyId) => {
    if (!crewId) {
      alert('Enter a crew user ID to dispatch to')
      return
    }
    try {
      await axios.post(
        `${API}/anomalies/${anomalyId}/dispatch`,
        { crew_id: Number(crewId) },
        authHeaders(),
      )
      alert('Crew dispatch sent!')
      fetchAnomalies()
    } catch (err) {
      alert('Failed to dispatch: ' + (err.response?.data?.detail || err.message))
    }
  }

  if (loading) return <div className="flex justify-center items-center h-screen">Loading...</div>

  return (
    <div className="p-6 bg-gray-100 min-h-screen">
      <div className="max-w-4xl mx-auto">
        <h1 className="text-3xl font-bold mb-6">Dispatch Console</h1>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
          <div className="bg-white rounded-lg shadow p-4">
            <h2 className="text-xl font-bold mb-4">Anomalies</h2>
            <div className="space-y-2 max-h-96 overflow-y-auto">
              {anomalies.length === 0 && <p className="text-gray-500">No anomalies.</p>}
              {anomalies.map((anom) => (
                <div
                  key={anom.id}
                  onClick={() => setSelectedAnomaly(anom)}
                  className={`p-3 rounded cursor-pointer ${
                    selectedAnomaly?.id === anom.id
                      ? 'bg-blue-100 border-2 border-blue-500'
                      : 'bg-gray-100'
                  }`}
                >
                  <p className="font-medium">{anom.nrw_type?.toUpperCase() || 'UNCLASSIFIED'}</p>
                  <p className="text-sm text-gray-600">
                    {anom.segment_id} — {anom.zone}
                  </p>
                  <p className="text-sm text-gray-600">
                    {anom.estimated_loss_lpd ?? '—'} L/day • status: {anom.status}
                  </p>
                </div>
              ))}
            </div>
          </div>

          {selectedAnomaly && (
            <div className="bg-white rounded-lg shadow p-4">
              <h2 className="text-xl font-bold mb-4">Dispatch Details</h2>
              <div className="space-y-3">
                <div>
                  <span className="font-medium">Type: </span>
                  {selectedAnomaly.nrw_type?.toUpperCase() || 'N/A'}
                </div>
                <div>
                  <span className="font-medium">Segment: </span>
                  {selectedAnomaly.segment_id}
                </div>
                <div>
                  <span className="font-medium">Zone: </span>
                  {selectedAnomaly.zone}
                </div>
                <div>
                  <span className="font-medium">Lat/Lng: </span>
                  {selectedAnomaly.latitude}, {selectedAnomaly.longitude}
                </div>
                <div>
                  <span className="font-medium">Loss: </span>
                  {selectedAnomaly.estimated_loss_lpd ?? '—'} L/day
                </div>
                <div>
                  <label className="block text-sm font-medium mb-1">Crew User ID</label>
                  <input
                    type="number"
                    value={crewId}
                    onChange={(e) => setCrewId(e.target.value)}
                    placeholder="e.g. 3"
                    className="w-full px-3 py-2 border rounded"
                  />
                </div>
                <button
                  onClick={() => handleDispatch(selectedAnomaly.id)}
                  className="w-full bg-green-600 text-white py-2 rounded font-medium hover:bg-green-700"
                >
                  Send WhatsApp Dispatch
                </button>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
