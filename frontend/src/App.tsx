import { Routes, Route, Navigate } from 'react-router-dom'
import { useAuth0 } from '@auth0/auth0-react'
import Layout from './components/Layout'
import OrgGate from './components/OrgGate'
import ProtectedRoute from './components/ProtectedRoute'
import Login from './pages/Login'
import Dashboard from './pages/Dashboard'
import OwnerDashboard from './pages/OwnerDashboard'
import EmployeeDashboard from './pages/EmployeeDashboard'
import MemberDetail from './pages/MemberDetail'
import Profile from './pages/Profile'
import Users from './pages/Users'
import AdminOrganisations from './pages/AdminOrganisations'
import { usePermissions } from './hooks/usePermissions'

function LandingRedirect() {
  const { can, isLoading } = usePermissions()
  if (isLoading) {
    return (
      <div className="flex min-h-[60vh] items-center justify-center text-sm text-gray-500">
        <span className="mr-2 inline-block h-3 w-3 animate-spin rounded-full border-2 border-gray-300 border-t-brand-500" />
        Loading…
      </div>
    )
  }
  const target = can('analytics:view') ? '/analytics' : can('queue:view') ? '/queue' : '/profile'
  return <Navigate to={target} replace />
}

function App() {
  const { isLoading } = useAuth0()

  if (isLoading) {
    return (
      <div className="flex h-screen items-center justify-center">
        <div className="h-10 w-10 animate-spin rounded-full border-4 border-brand-500 border-t-transparent" />
      </div>
    )
  }

  return (
    <Routes>
      <Route path="/login" element={<Login />} />
      <Route
        path="/"
        element={
          <ProtectedRoute>
            <OrgGate>
              <Layout />
            </OrgGate>
          </ProtectedRoute>
        }
      >
        <Route index element={<LandingRedirect />} />
        <Route path="user" element={<Dashboard />} />
        <Route path="user/:userId" element={<MemberDetail />} />
        <Route path="analytics" element={<OwnerDashboard />} />
        <Route path="queue" element={<EmployeeDashboard />} />
        <Route path="profile" element={<Profile />} />
        <Route path="users" element={<Users />} />
        <Route path="admin/organisations" element={<AdminOrganisations />} />
      </Route>
      <Route path="*" element={<LandingRedirect />} />
    </Routes>
  )
}

export default App
