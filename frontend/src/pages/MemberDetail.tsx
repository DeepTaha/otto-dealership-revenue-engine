import { useEffect, useMemo, useState } from 'react'
import { Link, Navigate, useNavigate, useParams } from 'react-router-dom'
import { useAuth0 } from '@auth0/auth0-react'
import { useApi } from '../hooks/useApi'
import { usePermissions } from '../hooks/usePermissions'
import ConfirmModal from '../components/ConfirmModal'

type Role = 'admin' | 'editor' | 'viewer'

interface Member {
  user_id: string
  email: string
  display_name: string | null
  avatar_url: string | null
  is_active: boolean
  role: Role
  invited_by: string | null
  joined_at: string
  last_synced_at: string | null
}

interface OrgRow {
  slug: string
  name: string
  role: Role | null
}

const orgSlug = import.meta.env.VITE_ORG_SLUG ?? 'default'
const ROLES: Role[] = ['admin', 'editor', 'viewer']

interface Form {
  display_name: string
  email: string
  avatar_url: string
  role: Role
  is_active: boolean
}

function memberToForm(m: Member): Form {
  return {
    display_name: m.display_name ?? '',
    email: m.email,
    avatar_url: m.avatar_url ?? '',
    role: m.role,
    is_active: m.is_active,
  }
}

function diffForm(original: Form, current: Form) {
  const patch: Partial<Form> = {}
  ;(Object.keys(current) as (keyof Form)[]).forEach((k) => {
    if (current[k] !== original[k]) (patch as Record<string, unknown>)[k] = current[k]
  })
  // Empty-string display_name / avatar_url → null on backend
  if ('display_name' in patch && patch.display_name === '') (patch as Record<string, unknown>).display_name = null
  if ('avatar_url' in patch && patch.avatar_url === '') (patch as Record<string, unknown>).avatar_url = null
  return patch
}

export default function MemberDetail() {
  const { userId } = useParams<{ userId: string }>()
  const navigate = useNavigate()
  const { request } = useApi()
  const { user: authUser } = useAuth0()
  const { permissions, isLoading: permsLoading } = usePermissions()
  const canManage = permissions.includes('manage:users')

  const [member, setMember] = useState<Member | null>(null)
  const [orgName, setOrgName] = useState<string | null>(null)
  const [original, setOriginal] = useState<Form | null>(null)
  const [form, setForm] = useState<Form | null>(null)
  const [loading, setLoading] = useState(true)
  const [notFound, setNotFound] = useState(false)
  const [saveError, setSaveError] = useState<string | null>(null)
  const [saved, setSaved] = useState(false)
  const [saving, setSaving] = useState(false)
  const [confirmOpen, setConfirmOpen] = useState(false)

  useEffect(() => {
    if (!userId) return
    let cancelled = false
    ;(async () => {
      try {
        const [orgs, members] = await Promise.all([
          request<OrgRow[]>('/orgs'),
          request<Member[]>(`/orgs/${orgSlug}/users`),
        ])
        const orgMatch = orgs.find((o) => o.slug === orgSlug)
        const m = members.find((x) => x.user_id === userId) ?? null
        if (cancelled) return
        setOrgName(orgMatch?.name ?? orgSlug)
        if (!m) {
          setNotFound(true)
        } else {
          setMember(m)
          const f = memberToForm(m)
          setOriginal(f)
          setForm(f)
        }
        setLoading(false)
      } catch (e) {
        if (!cancelled) {
          setSaveError(e instanceof Error ? e.message : 'Failed to load member')
          setLoading(false)
        }
      }
    })()
    return () => {
      cancelled = true
    }
  }, [request, userId])

  const isSelf = useMemo(() => {
    if (!member || !authUser?.email) return false
    return member.email === authUser.email
  }, [member, authUser])

  const dirty = useMemo(() => {
    if (!form || !original) return false
    return Object.keys(diffForm(original, form)).length > 0
  }, [form, original])

  if (permsLoading || loading) {
    return (
      <div className="flex min-h-[60vh] items-center justify-center text-sm text-gray-500">
        <span className="mr-2 inline-block h-3 w-3 animate-spin rounded-full border-2 border-gray-300 border-t-brand-500" />
        Loading…
      </div>
    )
  }

  if (!canManage) {
    return <Navigate to="/user" replace />
  }

  if (notFound || !member || !form) {
    return (
      <div className="mx-auto max-w-md rounded-xl border border-gray-200 bg-white p-8 text-center shadow-sm">
        <h1 className="text-xl font-bold text-gray-900">Member not found</h1>
        <p className="mt-2 text-sm text-gray-500">
          The member you're looking for doesn't exist or you don't have access to view them.
        </p>
        <Link
          to="/user"
          className="mt-6 inline-block rounded-lg bg-brand-500 px-4 py-2 text-sm font-semibold text-white hover:bg-brand-600"
        >
          Back to Users
        </Link>
      </div>
    )
  }

  async function handleSave(e: React.FormEvent) {
    e.preventDefault()
    if (!form || !original || !dirty) return
    setSaving(true)
    setSaveError(null)
    setSaved(false)
    try {
      const patch = { ...diffForm(original, form), role: form.role }
      const updated = await request<Member>(`/orgs/${orgSlug}/users/${userId}`, {
        method: 'PATCH',
        body: JSON.stringify(patch),
      })
      const next = memberToForm(updated)
      setMember(updated)
      setOriginal(next)
      setForm(next)
      setSaved(true)
      setTimeout(() => setSaved(false), 2500)
    } catch (e) {
      setSaveError(e instanceof Error ? e.message : 'Failed to save')
    } finally {
      setSaving(false)
    }
  }

  async function handleDelete() {
    await request<void>(`/orgs/${orgSlug}/users/${userId}`, { method: 'DELETE' })
    navigate('/user', { replace: true })
  }

  const initial = (form.display_name || form.email || 'U').charAt(0).toUpperCase()

  return (
    <div className="mx-auto max-w-2xl">
      <div className="mb-6">
        <Link to="/user" className="text-sm text-gray-500 hover:text-gray-800">
          ← Back to Users
        </Link>
        <h1 className="mt-2 text-2xl font-bold text-gray-900">Manage Member</h1>
        <p className="mt-1 text-sm text-gray-500">
          Edit profile, role, and status. Changes apply immediately.
        </p>
      </div>

      {isSelf && (
        <p className="mb-4 rounded-lg bg-amber-50 px-4 py-3 text-sm text-amber-800">
          You're editing your own account. Removing yourself is disabled.
        </p>
      )}

      <form
        onSubmit={handleSave}
        className="space-y-5 rounded-xl border border-gray-200 bg-white p-6 shadow-sm"
      >
        <div className="flex items-center gap-4">
          <div className="flex h-16 w-16 shrink-0 items-center justify-center overflow-hidden rounded-full bg-brand-500 text-xl font-semibold text-white">
            {form.avatar_url ? (
              <img src={form.avatar_url} alt="" className="h-full w-full object-cover" />
            ) : (
              initial
            )}
          </div>
          <div className="min-w-0 flex-1">
            <p className="truncate text-sm font-semibold text-gray-900">
              {form.display_name || '—'}
            </p>
            <p className="truncate text-xs text-gray-500">{member.email}</p>
          </div>
        </div>

        <Field label="Display Name">
          <input
            type="text"
            value={form.display_name}
            onChange={(e) => setForm({ ...form, display_name: e.target.value })}
            className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-brand-500 focus:outline-none focus:ring-1 focus:ring-brand-500"
            placeholder="Full name"
          />
        </Field>

        <Field label="Email">
          <input
            type="email"
            value={form.email}
            onChange={(e) => setForm({ ...form, email: e.target.value })}
            className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-brand-500 focus:outline-none focus:ring-1 focus:ring-brand-500"
          />
        </Field>

        <Field label="Avatar URL">
          <input
            type="url"
            value={form.avatar_url}
            onChange={(e) => setForm({ ...form, avatar_url: e.target.value })}
            className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-brand-500 focus:outline-none focus:ring-1 focus:ring-brand-500"
            placeholder="https://…"
          />
        </Field>

        <Field label="Role">
          <select
            value={form.role}
            onChange={(e) => setForm({ ...form, role: e.target.value as Role })}
            className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-brand-500 focus:outline-none focus:ring-1 focus:ring-brand-500"
          >
            {ROLES.map((r) => (
              <option key={r} value={r}>
                {r.charAt(0).toUpperCase() + r.slice(1)}
              </option>
            ))}
          </select>
        </Field>

        <Field label="Status">
          <label className="flex items-center gap-2 text-sm text-gray-700">
            <input
              type="checkbox"
              checked={form.is_active}
              onChange={(e) => setForm({ ...form, is_active: e.target.checked })}
              className="h-4 w-4 rounded border-gray-300 text-brand-500 focus:ring-brand-500"
            />
            Active
          </label>
        </Field>

        <Field label="User ID" hint="Read-only">
          <p className="break-all rounded-lg border border-gray-200 bg-gray-50 px-3 py-2 font-mono text-xs text-gray-600">
            {member.user_id}
          </p>
        </Field>

        <Field label="Joined" hint="Read-only">
          <p className="rounded-lg border border-gray-200 bg-gray-50 px-3 py-2 text-sm text-gray-600">
            {new Date(member.joined_at).toLocaleString()}
          </p>
        </Field>

        {saveError && (
          <p className="rounded-lg bg-red-50 px-4 py-3 text-sm text-red-700">{saveError}</p>
        )}
        {saved && (
          <p className="rounded-lg bg-green-50 px-4 py-3 text-sm text-green-700">
            Changes saved.
          </p>
        )}

        <div className="flex justify-end pt-2">
          <button
            type="submit"
            disabled={!dirty || saving}
            className="rounded-lg bg-brand-500 px-4 py-2 text-sm font-semibold text-white hover:bg-brand-600 disabled:opacity-60"
          >
            {saving ? 'Saving…' : 'Save changes'}
          </button>
        </div>
      </form>

      <div className="mt-8 rounded-xl border border-red-200 bg-red-50/50 p-6">
        <h2 className="text-sm font-semibold text-red-900">Danger zone</h2>
        <p className="mt-1 text-sm text-red-700">
          Removing a member revokes their access immediately. This cannot be undone.
        </p>
        <button
          type="button"
          disabled={isSelf}
          onClick={() => setConfirmOpen(true)}
          className="mt-4 rounded-lg bg-red-600 px-4 py-2 text-sm font-semibold text-white hover:bg-red-700 disabled:opacity-50"
        >
          Remove member
        </button>
      </div>

      <ConfirmModal
        open={confirmOpen}
        title="Remove member"
        description={
          <>
            Remove <strong>{form.display_name || form.email}</strong> from{' '}
            <strong>{orgName}</strong>? This cannot be undone.
          </>
        }
        confirmLabel="Remove"
        destructive
        onConfirm={handleDelete}
        onClose={() => setConfirmOpen(false)}
      />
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
