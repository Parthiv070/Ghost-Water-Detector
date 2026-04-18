import React from 'react'

export default function Dashboard() {
  return (
    <div style={{ padding: '24px' }}>
      <h1>Dashboard</h1>
      <p>Real-time anomaly detection and monitoring dashboard</p>
      <div style={{
        background: 'white',
        padding: '24px',
        borderRadius: '8px',
        marginTop: '16px',
        boxShadow: '0 1px 3px rgba(0,0,0,0.1)'
      }}>
        <p style={{ color: '#5f6368' }}>Loading dashboard...</p>
      </div>
    </div>
  )
}
