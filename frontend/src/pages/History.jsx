import { useState, useEffect } from 'react'
import axios from 'axios'

export default function History() {
  const [anomalies, setAnomalies] = useState([])
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    fetchHistory()
  }, [])

  const fetchHistory = async () => {
    try {
      const token = localStorage.getItem('access_token')
      const response = await axios.get('http://localhost:8000/api/anomalies?status=resolved', {
        headers: { Authorization: `Bearer ${token}` }
      })
      setAnomalies(response.data.anomalies || [])
    } catch (error) {
      console.error('Error fetching history:', error)
    } finally {
      setLoading(false)
    }
  }

  const handleExportCSV = async () => {
    try {
      const token = localStorage.getItem('access_token')
      const response = await axios.get('http://localhost:8000/api/dashboard/export/csv', {
        headers: { Authorization: `Bearer ${token}` },
        responseType: 'blob'
      })
      const url = window.URL.createObjectURL(new Blob([response.data]))
      const link = document.createElement('a')
      link.href = url
      link.setAttribute('download', 'anomalies.csv')
      document.body.appendChild(link)
      link.click()
    } catch (error) {
      alert('Failed to export CSV')
    }
  }

  if (loading) return <div className="flex justify-center items-center h-screen">Loading...</div>

  return (
    <div className="p-6 bg-gray-100 min-h-screen">
      <div className="max-w-6xl mx-auto">
        <div className="flex justify-between items-center mb-6">
          <h1 className="text-3xl font-bold">Resolution History</h1>
          <button
            onClick={handleExportCSV}
            className="bg-blue-600 text-white px-4 py-2 rounded hover:bg-blue-700"
          >
            Export CSV
          </button>
        </div>
        
        <div className="bg-white rounded-lg shadow overflow-x-auto">
          <table className="w-full">
            <thead className="bg-gray-200">
              <tr>
                <th className="px-4 py-2 text-left">Type</th>
                <th className="px-4 py-2 text-left">Location</th>
                <th className="px-4 py-2 text-left">Zone</th>
                <th className="px-4 py-2 text-left">Loss (L/day)</th>
                <th className="px-4 py-2 text-left">Status</th>
                <th className="px-4 py-2 text-left">Resolved At</th>
              </tr>
            </thead>
            <tbody>
              {anomalies.map((anom) => (
                <tr key={anom.id} className="border-t hover:bg-gray-50">
                  <td className="px-4 py-2">
                    <span className={`px-2 py-1 rounded text-white text-sm ${
                      anom.nrw_type === 'burst' ? 'bg-red-600' :
                      anom.nrw_type === 'seepage' ? 'bg-yellow-600' :
                      'bg-orange-600'
                    }`}>
                      {anom.nrw_type?.toUpperCase()}
                    </span>
                  </td>
                  <td className="px-4 py-2">{anom.segment_id}</td>
                  <td className="px-4 py-2">{anom.zone}</td>
                  <td className="px-4 py-2">{anom.estimated_loss_lpd}</td>
                  <td className="px-4 py-2">
                    <span className="px-2 py-1 bg-green-100 text-green-800 rounded">✓ Resolved</span>
                  </td>
                  <td className="px-4 py-2">{anom.timestamp ? new Date(anom.timestamp).toLocaleString() : '—'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  )
}