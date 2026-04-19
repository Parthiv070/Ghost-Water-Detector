import { useState, useEffect } from 'react'
import { BrowserRouter as Router, Routes, Route, Navigate } from 'react-router-dom'
import { AuthProvider } from './context/AuthContext'
import useAuth from './hooks/useAuth'

// Pages
import Login from './pages/Login'
import Dashboard from './pages/Dashboard'
import DispatchConsole from './pages/DispatchConsole'
import History from './pages/History'

// Components
import Navbar from './components/Navbar'

const ProtectedRoute = ({ element }) => {
  const { user, loading } = useAuth()
  
  if (loading) return <div className="flex justify-center items-center h-screen">Loading...</div>
  return user ? element : <Navigate to="/login" />
}

function AppContent() {
  const { user } = useAuth()

  return (
    <Router>
      {user && <Navbar />}
      <Routes>
        <Route path="/login" element={<Login />} />
        <Route path="/dashboard" element={<ProtectedRoute element={<Dashboard />} />} />
        <Route path="/dispatch" element={<ProtectedRoute element={<DispatchConsole />} />} />
        <Route path="/history" element={<ProtectedRoute element={<History />} />} />
        <Route path="/" element={user ? <Navigate to="/dashboard" /> : <Navigate to="/login" />} />
      </Routes>
    </Router>
  )
}

export default function App() {
  return (
    <AuthProvider>
      <AppContent />
    </AuthProvider>
  )
}
