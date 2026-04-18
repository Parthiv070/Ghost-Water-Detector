import React from 'react'

export default function History() {
  return (
    <div style={{ padding: '24px' }}>
      <h1>History & Analytics</h1>
      <p>View anomaly history and export data</p>
      <div style={{
        background: 'white',
        padding: '24px',
        borderRadius: '8px',
        marginTop: '16px',
        boxShadow: '0 1px 3px rgba(0,0,0,0.1)'
      }}>
        <p style={{ color: '#5f6368' }}>Loading history...</p>
      </div>
    </div>
  )
}
