import axios from 'axios'

const API_URL = process.env.REACT_APP_API_URL || 'http://localhost:8000'

const apiClient = axios.create({
  baseURL: `${API_URL}/api`,
  headers: {
    'Content-Type': 'application/json'
  }
})

// Add token to requests
apiClient.interceptors.request.use((config) => {
  const token = localStorage.getItem('token')
  if (token) {
    config.headers.Authorization = `Bearer ${token}`
  }
  return config
})

// API Methods
export const api = {
  // Health Check
  health: () => apiClient.get('/health'),

  // Anomalies
  getAnomalies: (params) => apiClient.get('/anomalies', { params }),
  getAnomalyById: (id) => apiClient.get(`/anomalies/${id}`),
  uploadCSV: (file) => {
    const formData = new FormData()
    formData.append('file', file)
    return apiClient.post('/anomalies/upload', formData, {
      headers: { 'Content-Type': 'multipart/form-data' }
    })
  },

  // Dashboard
  getDashboardSummary: () => apiClient.get('/dashboard/summary'),
  getZoneStats: () => apiClient.get('/dashboard/zone-stats'),

  // Dispatch
  dispatchAnomaly: (anomaly_id, crew_id) =>
    apiClient.post(`/anomalies/${anomaly_id}/dispatch`, { crew_id }),

  // History
  getHistory: (params) => apiClient.get('/history', { params }),
  exportCSV: (params) => apiClient.get('/history/export', { params, responseType: 'blob' }),

  // Field Crews
  getCrews: () => apiClient.get('/crews'),
  getNearestCrew: (lat, lng) => apiClient.get('/crews/nearest', { params: { lat, lng } }),
}

export default apiClient
