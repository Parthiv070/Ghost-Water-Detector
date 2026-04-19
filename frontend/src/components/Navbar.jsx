import { useNavigate } from 'react-router-dom'
import useAuth from '../hooks/useAuth'

export default function Navbar() {
  const navigate = useNavigate()
  const { user, logout } = useAuth()

  const handleLogout = () => {
    logout()
    navigate('/login')
  }

  return (
    <nav className="bg-blue-600 text-white shadow-lg">
      <div className="max-w-7xl mx-auto px-6 py-4 flex justify-between items-center">
        <div className="flex items-center gap-2">
          <span className="text-2xl">🌊</span>
          <h1 className="text-xl font-bold">Ghost Water Detector</h1>
        </div>
        
        <div className="flex items-center gap-6">
          <button onClick={() => navigate('/dashboard')} className="hover:opacity-80">
            Dashboard
          </button>
          <button onClick={() => navigate('/dispatch')} className="hover:opacity-80">
            Dispatch
          </button>
          <button onClick={() => navigate('/history')} className="hover:opacity-80">
            History
          </button>
          
          <div className="border-l border-blue-400 pl-6">
            <span className="text-sm">{user?.username}</span>
            <button
              onClick={handleLogout}
              className="ml-4 bg-red-600 px-3 py-1 rounded hover:bg-red-700"
            >
              Logout
            </button>
          </div>
        </div>
      </div>
    </nav>
  )
}