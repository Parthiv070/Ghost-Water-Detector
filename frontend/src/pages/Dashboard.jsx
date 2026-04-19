import { useState, useEffect } from 'react'
import { useNavigate } from 'react-router-dom'
import axios from 'axios'
import AnomalyMap from '../components/AnomalyMap'
import KPIDashboard from '../components/KPIDashboard'
import PredictForm from '../components/PredictForm'

export default function Dashboard() {
  const [anomalies, setAnomalies] = useState([])
  const [summary, setSummary] = useState(null)
  const [loading, setLoading] = useState(true)
  const navigate = useNavigate()

  useEffect(() => {
    fetchData()
    const interval = setInterval(fetchData, 30000) // Refresh every 30 seconds
    return () => clearInterval(interval)
  }, [])

  const fetchData = async () => {
    try {
      const token = localStorage.getItem('access_token')
      
      const [anomRes, summaryRes] = await Promise.all([
        axios.get('http://localhost:8000/api/anomalies', {
          headers: { Authorization: `Bearer ${token}` }
        }),
        axios.get('http://localhost:8000/api/dashboard/summary', {
          headers: { Authorization: `Bearer ${token}` }
        })
      ])
      
      setAnomalies(anomRes.data.anomalies || [])
      setSummary(summaryRes.data)
    } catch (error) {
      console.error('Error fetching data:', error)
    } finally {
      setLoading(false)
    }
  }

  if (loading) {
    return <div className="flex justify-center items-center h-screen">Loading...</div>
  }

  return (
    <div className="p-6 bg-gray-100 min-h-screen">
      <div className="max-w-7xl mx-auto">
        <h1 className="text-3xl font-bold mb-6 text-gray-800">Dashboard</h1>
        
        {summary && <KPIDashboard summary={summary} />}
        
        <div className="mt-8">
          <PredictForm onAnomalyCreated={() => fetchData()} />
        </div>

        <div className="mt-8">
          <h2 className="text-2xl font-bold mb-4">Active Leaks Map</h2>
          <AnomalyMap anomalies={anomalies} onDispatch={(id) => navigate('/dispatch')} />
        </div>
      </div>
    </div>
  )
}