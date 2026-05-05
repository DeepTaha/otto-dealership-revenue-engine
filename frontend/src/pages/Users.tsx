import { useState, useEffect } from 'react'
import { Navigate } from 'react-router-dom'
import { useApi } from '../hooks/useApi'
import { usePermissions } from '../hooks/usePermissions'

type Role = 'admin' | 'editor' | 'viewer'

interface InviteForm {
  email: string
  display_name: string
  role: Role
}

interface User {
  user_id: string
  email: string
  display_name: string | null
  avatar_url: string | null
  is_active: boolean
  role: string
  invited_by: string | null
  joined_at: string
  last_synced_at: string | null
}

const ROLES: Role[] = ['admin', 'editor', 'viewer']

export default function Users() {
  const { request } = useApi()
  const { permissions, isLoading: permsLoading } = usePermissions()

  // Fallback: Try permissions first, then check role directly if permissions aren't configured
  const [currentUser, setCurrentUser] = useState<User | null>(null)
  const [loadingUser, setLoadingUser] = useState(true)

  useEffect(() => {
    async function loadCurrentUser() {
      try {
        const user = await request<User>('/users/me')
        setCurrentUser(user)
        console.log('Current user from /users/me:', user) // Debug logging
      } catch (err) {
        console.error('Failed to load current user:', err)
      } finally {
        setLoadingUser(false)
      }
    }
    loadCurrentUser()
  }, [request])

  const canInvite = permissions.includes('users:invite') || currentUser?.role === 'admin'

  const [form, setForm] = useState<InviteForm>({ email: '', display_name: '', role: 'viewer' })
  const [status, setStatus] = useState<'idle' | 'loading' | 'success' | 'error'>('idle')
  const [errorMsg, setErrorMsg] = useState('')

  if (permsLoading || loadingUser) {
    return (
      <div className="flex min-h-[60vh] items-center justify-center text-sm text-gray-500">
        <span className="mr-2 inline-block h-3 w-3 animate-spin rounded-full border-2 border-gray-300 border-t-brand-500" />
        Loading…
      </div>
    )
  }
  if (!canInvite) {
    return <Navigate to="/user" replace />
  }

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault()
    setStatus('loading')
    setErrorMsg('')
    try {
      await request(`/users`, {
        method: 'POST',
        body: JSON.stringify(form),
      })
      setStatus('success')
      setForm({ email: '', display_name: '', role: 'viewer' })
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : 'Unknown error')
      setStatus('error')
    }
  }

  return (
    <div>
      <div className="mb-8">
        <h1 className="text-2xl font-bold text-gray-900">Invite User</h1>
        <p className="mt-1 text-sm text-gray-500">
          Send an invite to a new team member. They will receive an email to set up their password.
        </p>
      </div>

      <form onSubmit={handleSubmit} className="space-y-5 rounded-xl border border-gray-200 bg-white p-6 shadow-sm">
        <div>
          <label className="mb-1 block text-sm font-medium text-gray-700">Email</label>
          <input
            type="email"
            required
            value={form.email}
            onChange={(e) => setForm((f) => ({ ...f, email: e.target.value }))}
            className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-brand-500 focus:outline-none focus:ring-1 focus:ring-brand-500"
            placeholder="user@example.com"
          />
        </div>

        <div>
          <label className="mb-1 block text-sm font-medium text-gray-700">Display Name</label>
          <input
            type="text"
            required
            value={form.display_name}
            onChange={(e) => setForm((f) => ({ ...f, display_name: e.target.value }))}
            className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-brand-500 focus:outline-none focus:ring-1 focus:ring-brand-500"
            placeholder="Jane Smith"
          />
        </div>

        <div>
          <label className="mb-1 block text-sm font-medium text-gray-700">Role</label>
          <select
            value={form.role}
            onChange={(e) => setForm((f) => ({ ...f, role: e.target.value as Role }))}
            className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-brand-500 focus:outline-none focus:ring-1 focus:ring-brand-500"
          >
            {ROLES.map((r) => (
              <option key={r} value={r}>
                {r.charAt(0).toUpperCase() + r.slice(1)}
              </option>
            ))}
          </select>
        </div>

        {status === 'success' && (
          <p className="rounded-lg bg-green-50 px-4 py-3 text-sm text-green-700">
            Invitation sent successfully.
          </p>
        )}
        {status === 'error' && (
          <p className="rounded-lg bg-red-50 px-4 py-3 text-sm text-red-700">{errorMsg}</p>
        )}

        <button
          type="submit"
          disabled={status === 'loading'}
          className="w-full rounded-lg bg-brand-500 px-4 py-2.5 text-sm font-semibold text-white hover:bg-brand-600 disabled:opacity-60"
        >
          {status === 'loading' ? 'Sending invite…' : 'Send Invite'}
        </button>
      </form>
    </div>
  )
}
