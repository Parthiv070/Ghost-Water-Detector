import React from 'react'
import { Link } from 'react-router-dom'

export default function Sidebar({ onLogout, user }) {
  return (
    <aside style={{
      width: '250px',
      background: '#1f1f1f',
      color: 'white',
      padding: '20px 0',
      overflow: 'auto',
      boxShadow: '2px 0 4px rgba(0,0,0,0.1)'
    }}>
      <nav style={{ padding: '0 12px' }}>
        <div style={{ padding: '12px 16px', marginBottom: '24px', borderBottom: '1px solid #444' }}>
          <p style={{ margin: 0, fontSize: '12px', color: '#9e9e9e' }}>Navigation</p>
        </div>

        <Link to="/dashboard" style={{
          display: 'block',
          padding: '12px 16px',
          color: '#e8e8e8',
          textDecoration: 'none',
          borderRadius: '4px',
          marginBottom: '8px',
          transition: 'all 0.2s ease'
        }}
        onMouseEnter={(e) => { e.currentTarget.style.background = '#333'; e.currentTarget.style.color = 'white'; }}
        onMouseLeave={(e) => { e.currentTarget.style.background = 'transparent'; e.currentTarget.style.color = '#e8e8e8'; }}
        >
          📊 Dashboard
        </Link>

        <Link to="/dispatch" style={{
          display: 'block',
          padding: '12px 16px',
          color: '#e8e8e8',
          textDecoration: 'none',
          border Radius: '4px',
          marginBottom: '8px',
          transition: 'all 0.2s ease'
        }}
        onMouseEnter={(e) => { e.currentTarget.style.background = '#333'; e.currentTarget.style.color = 'white'; }}
        onMouseLeave={(e) => { e.currentTarget.style.background = 'transparent'; e.currentTarget.style.color = '#e8e8e8'; }}
        >
          📤 Dispatch Console
        </Link>

        <Link to="/history" style={{
          display: 'block',
          padding: '12px 16px',
          color: '#e8e8e8',
          textDecoration: 'none',
          borderRadius: '4px',
          marginBottom: '8px',
          transition: 'all 0.2s ease'
        }}
        onMouseEnter={(e) => { e.currentTarget.style.background = '#333'; e.currentTarget.style.color = 'white'; }}
        onMouseLeave={(e) => { e.currentTarget.style.background = 'transparent'; e.currentTarget.style.color = '#e8e8e8'; }}
        >
          📋 History
        </Link>
      </nav>

      <div style={{ padding: '20px 12px', borderTop: '1px solid #444', marginTop: '24px' }}>
        <p style={{ fontSize: '11px', color: '#9e9e9e', margin: '0 0 12px 0' }}>System</p>
        <button
          onClick={onLogout}
          style={{
            width: '100%',
            padding: '10px',
            background: '#ea4335',
            color: 'white',
            border: 'none',
            borderRadius: '4px',
            cursor: 'pointer',
            fontSize: '13px',
            fontWeight: 500,
            transition: 'background 0.2s ease'
          }}
          onMouseEnter={(e) => e.currentTarget.style.background = '#c5221f'}
          onMouseLeave={(e) => e.currentTarget.style.background = '#ea4335'}
        >
          🚪 Logout
        </button>
      </div>
    </aside>
  )
}
