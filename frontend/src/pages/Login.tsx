import { useEffect } from 'react'
import { useAuth0 } from '@auth0/auth0-react'
import { useLocation, useNavigate } from 'react-router-dom'

interface LoginLocationState {
  from?: string
}

export default function Login() {
  const { loginWithRedirect, isAuthenticated, isLoading, error } = useAuth0()
  const navigate = useNavigate()
  const location = useLocation()

  const returnTo = (location.state as LoginLocationState | null)?.from ?? '/'

  useEffect(() => {
    if (!isLoading && isAuthenticated) {
      navigate(returnTo, { replace: true })
    }
  }, [isAuthenticated, isLoading, navigate, returnTo])

  if (isLoading) {
    return (
      <div className="flex h-screen items-center justify-center">
        <div className="h-10 w-10 animate-spin rounded-full border-4 border-brand-500 border-t-transparent" />
      </div>
    )
  }

  const handleLogin = () =>
    loginWithRedirect({
      appState: { returnTo },
    })

  return (
    <div className="flex min-h-screen items-center justify-center bg-gray-50">
      <div className="w-full max-w-md rounded-2xl bg-white p-10 shadow-lg">
        <div className="mb-8 text-center">
          <h1 className="text-2xl font-bold text-gray-900">Otto Revenue Engine</h1>
          <p className="mt-2 text-sm text-gray-500">
            AI communication platform for automotive dealerships
          </p>
        </div>

        <button
          onClick={handleLogin}
          className="w-full rounded-lg bg-brand-500 px-4 py-3 text-sm font-semibold text-white shadow-sm hover:bg-brand-600 focus:outline-none focus:ring-2 focus:ring-brand-500 focus:ring-offset-2:ring-offset-gray-900"
        >
          Sign in with email & password
        </button>

        {error && (
          <p className="mt-4 rounded-lg bg-red-50 px-4 py-3 text-sm text-red-700">
            {error.message}
          </p>
        )}

        <p className="mt-6 text-center text-xs text-gray-400">
          Access is by invitation only. Contact your administrator to request access.
        </p>
      </div>
    </div>
  )
}
