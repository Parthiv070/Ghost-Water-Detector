import React from 'react'

export default function Header({ user, onLogout }) {
  return (
    <header style={{
      background: 'white',
      borderBottom: '1px solid #e8e8e8',
      padding: '16px 24px',
      display: 'flex',
      justifyContent: 'space-between',
      alignItems: 'center',
      boxShadow: '0 1px 3px rgba(0,0,0,0.05)'
    }}>
      <div>
        <h2 style={{ margin: 0 }}>Ghost Water Detector</h2>
        <p style={{ margin: '4px 0 0 0', color: '#5f6368', fontSize: '12px' }}>
          Non-Revenue Water Detection System
        </p>
      </div>
      <div style={{ display: 'flex', alignItems: 'center', gap: '16px' }}>
        {user && <span style={{ color: '#5f6368' }}>👤 {user.username}</span>}
        <button
          onClick={onLogout}
          className="btn-outline"
          style={{ padding: '6px 12px', fontSize: '13px' }}
        >
          Logout
        </button>
      </div>
    </header>
  )
}
