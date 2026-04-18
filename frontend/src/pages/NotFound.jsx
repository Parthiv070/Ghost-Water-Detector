import React from 'react'

export default function NotFound() {
  return (
    <div style={{
      display: 'flex',
      flexDirection: 'column',
      alignItems: 'center',
      justifyContent: 'center',
      height: '100vh'
    }}>
      <h1>404</h1>
      <p>Page not found</p>
      <a href="/dashboard" style={{ color: '#1a73e8', textDecoration: 'none' }}>
        Go back to dashboard
      </a>
    </div>
  )
}
