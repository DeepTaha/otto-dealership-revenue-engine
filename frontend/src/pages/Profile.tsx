import { useEffect, useMemo, useState } from 'react'
import { useAuth0 } from '@auth0/auth0-react'
import { useApi } from '../hooks/useApi'

const orgSlug = import.meta.env.VITE_ORG_SLUG ?? 'default'

interface OrgRow {
  slug: string
  name: string
  role: 'admin' | 'editor' | 'viewer' | null
}

interface Member {
  user_id: string
  email: string
  display_name: string | null
  avatar_url: string | null
  is_active: boolean
  role: 'admin' | 'editor' | 'viewer'
  joined_at: string
}

export default function Profile() {
  const { user } = useAuth0()
  const { request } = useApi()

  const [me, setMe] = useState<Member | null>(null)
  const [orgInfo, setOrgInfo] = useState<{ name: string | null; role: string | null }>({
    name: null,
    role: null,
  })
  const [displayName, setDisplayName] = useState('')
  const [avatarUrl, setAvatarUrl] = useState('')
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [saved, setSaved] = useState(false)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    if (!user?.email) return
    let cancelled = false
    ;(async () => {
      try {
        const [orgs, members] = await Promise.all([
          request<OrgRow[]>('/orgs'),
          request<Member[]>(`/orgs/${orgSlug}/users`),
        ])
        if (cancelled) return
        const org = orgs.find((o) => o.slug === orgSlug)
        if (org) setOrgInfo({ name: org.name, role: org.role })
        const self = members.find((m) => m.email === user.email) ?? null
        if (self) {
          setMe(self)
          setDisplayName(self.display_name ?? '')
          setAvatarUrl(self.avatar_url ?? '')
        }
        setLoading(false)
      } catch (e) {
        if (!cancelled) {
          setError(e instanceof Error ? e.message : 'Failed to load profile')
          setLoading(false)
        }
      }
    })()
    return () => {
      cancelled = true
    }
  }, [request, user?.email])

  const dirty = useMemo(() => {
    if (!me) return false
    return (
      (displayName || null) !== (me.display_name ?? null) ||
      (avatarUrl || null) !== (me.avatar_url ?? null)
    )
  }, [me, displayName, avatarUrl])

  async function handleSave(e: React.FormEvent) {
    e.preventDefault()
    if (!me || !dirty || saving) return
    setSaving(true)
    setSaved(false)
    setError(null)
    try {
      const newName = displayName.trim() ? displayName : null
      const newAvatar = avatarUrl.trim() ? avatarUrl : null
      // Backend's PATCH model treats `role` as required, so we always send the
      // current role unchanged. Sending the same value is a no-op server-side.
      const patch = {
        role: me.role,
        display_name: newName,
        avatar_url: newAvatar,
      }

      const updated = await request<Member>(`/orgs/${orgSlug}/users/${me.user_id}`, {
        method: 'PATCH',
        body: JSON.stringify(patch),
      })
      setMe(updated)
      setDisplayName(updated.display_name ?? '')
      setAvatarUrl(updated.avatar_url ?? '')
      setSaved(true)
      setTimeout(() => setSaved(false), 2500)
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Failed to save')
    } finally {
      setSaving(false)
    }
  }

  if (loading) {
    return (
      <div className="flex min-h-[60vh] items-center justify-center text-sm text-gray-500">
        <span className="mr-2 inline-block h-3 w-3 animate-spin rounded-full border-2 border-gray-300 border-t-brand-500" />
        Loading…
      </div>
    )
  }

  const initial = (displayName || user?.email || 'U').charAt(0).toUpperCase()

  return (
    <div>
      <div className="mb-8">
        <h1 className="text-2xl font-bold text-gray-900">Profile</h1>
        <p className="mt-1 text-sm text-gray-500">
          View and edit your account details. Email and role are managed by your administrator.
        </p>
      </div>

      <form
        onSubmit={handleSave}
        className="space-y-5 rounded-xl border border-gray-200 bg-white p-6 shadow-sm"
      >
        <div className="flex items-center gap-4">
          <div className="flex h-16 w-16 shrink-0 items-center justify-center overflow-hidden rounded-full bg-brand-500 text-xl font-semibold text-white">
            {avatarUrl ? (
              <img src={avatarUrl} alt="" className="h-full w-full object-cover" />
            ) : (
              initial
            )}
          </div>
          <div className="min-w-0 flex-1">
            <p className="truncate text-sm font-semibold text-gray-900">{displayName || '—'}</p>
            <p className="truncate text-xs text-gray-500">{me?.email ?? user?.email}</p>
          </div>
        </div>

        <Field label="Display Name">
          <input
            type="text"
            value={displayName}
            onChange={(e) => setDisplayName(e.target.value)}
            className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-brand-500 focus:outline-none focus:ring-1 focus:ring-brand-500"
            placeholder="Your name"
          />
        </Field>

        <Field label="Avatar URL">
          <input
            type="url"
            value={avatarUrl}
            onChange={(e) => setAvatarUrl(e.target.value)}
            className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-brand-500 focus:outline-none focus:ring-1 focus:ring-brand-500"
            placeholder="https://…"
          />
        </Field>

        <Field label="Email" hint="Read-only · managed by Auth0">
          <input
            type="email"
            value={me?.email ?? user?.email ?? ''}
            readOnly
            className="w-full cursor-not-allowed rounded-lg border border-gray-200 bg-gray-50 px-3 py-2 text-sm text-gray-600"
          />
        </Field>

        <Field label="Role" hint="Read-only · assigned by your admin">
          <div className="flex h-[38px] items-center rounded-lg border border-gray-200 bg-gray-50 px-3 text-sm">
            {orgInfo.role ? (
              <span className="rounded-full bg-brand-50 px-2.5 py-0.5 text-xs font-medium capitalize text-brand-700">
                {orgInfo.role}
              </span>
            ) : (
              <span className="text-gray-500">—</span>
            )}
          </div>
        </Field>

        {orgInfo.name && (
          <Field label="Organisation" hint="Read-only">
            <input
              type="text"
              value={orgInfo.name}
              readOnly
              className="w-full cursor-not-allowed rounded-lg border border-gray-200 bg-gray-50 px-3 py-2 text-sm text-gray-600"
            />
          </Field>
        )}

        {error && (
          <p className="rounded-lg bg-red-50 px-4 py-3 text-sm text-red-700">{error}</p>
        )}
        {saved && (
          <p className="rounded-lg bg-green-50 px-4 py-3 text-sm text-green-700">
            Profile saved.
          </p>
        )}

        <div className="flex justify-end pt-2">
          <button
            type="submit"
            disabled={!dirty || saving || !me}
            className="rounded-lg bg-brand-500 px-4 py-2 text-sm font-semibold text-white hover:bg-brand-600 disabled:opacity-60"
          >
            {saving ? 'Saving…' : 'Save changes'}
          </button>
        </div>
      </form>
    </div>
  )
}

function Field({
  label,
  hint,
  children,
}: {
  label: string
  hint?: string
  children: React.ReactNode
}) {
  return (
    <div>
      <div className="mb-1 flex items-baseline justify-between">
        <label className="block text-sm font-medium text-gray-700">{label}</label>
        {hint && <span className="text-xs text-gray-400">{hint}</span>}
      </div>
      {children}
    </div>
  )
}
