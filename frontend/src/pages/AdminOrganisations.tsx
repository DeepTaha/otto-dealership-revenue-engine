import { useEffect, useState } from 'react'
import { Navigate } from 'react-router-dom'
import { useApi } from '../hooks/useApi'
import { useCanCreateOrgs } from '../hooks/useRoles'

interface Organisation {
  id: string
  name: string
  slug: string
  is_active: boolean
  created_at: string
}

interface CreateForm {
  name: string
  slug: string
}

const SLUG_REGEX = /^[a-z0-9](?:[a-z0-9-]{0,98}[a-z0-9])?$/

export default function AdminOrganisations() {
  const canManageOrgs = useCanCreateOrgs()
  const { request } = useApi()

  const [orgs, setOrgs] = useState<Organisation[] | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [busyId, setBusyId] = useState<string | null>(null)
  const [editing, setEditing] = useState<string | null>(null)
  const [draftName, setDraftName] = useState('')
  const [createForm, setCreateForm] = useState<CreateForm>({ name: '', slug: '' })
  const [creating, setCreating] = useState(false)

  useEffect(() => {
    if (!canManageOrgs) return
    let cancelled = false
    request<Organisation[]>('/organisations')
      .then((rows) => {
        if (!cancelled) setOrgs(rows)
      })
      .catch((e) => {
        if (!cancelled) {
          setError(e instanceof Error ? e.message : 'Failed to load organisations')
          setOrgs([])
        }
      })
    return () => {
      cancelled = true
    }
  }, [canManageOrgs, request])

  if (!canManageOrgs) return <Navigate to="/" replace />

  async function startRename(org: Organisation) {
    setEditing(org.id)
    setDraftName(org.name)
  }

  async function saveRename(org: Organisation) {
    if (!draftName.trim() || draftName.trim() === org.name) {
      setEditing(null)
      return
    }
    setBusyId(org.id)
    try {
      const updated = await request<Organisation>(`/organisations/${org.id}`, {
        method: 'PATCH',
        body: JSON.stringify({ name: draftName.trim() }),
      })
      setOrgs((rows) => rows?.map((r) => (r.id === org.id ? { ...r, name: updated.name } : r)) ?? null)
      setEditing(null)
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Rename failed')
    } finally {
      setBusyId(null)
    }
  }

  async function toggleActive(org: Organisation) {
    setBusyId(org.id)
    try {
      if (org.is_active) {
        await request<void>(`/organisations/${org.id}`, { method: 'DELETE' })
        setOrgs((rows) => rows?.map((r) => (r.id === org.id ? { ...r, is_active: false } : r)) ?? null)
      } else {
        const updated = await request<Organisation>(`/organisations/${org.id}`, {
          method: 'PATCH',
          body: JSON.stringify({ is_active: true }),
        })
        setOrgs((rows) =>
          rows?.map((r) => (r.id === org.id ? { ...r, is_active: updated.is_active } : r)) ?? null,
        )
      }
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Update failed')
    } finally {
      setBusyId(null)
    }
  }

  async function handleCreate(e: React.FormEvent) {
    e.preventDefault()
    setError(null)
    if (!createForm.name.trim() || !SLUG_REGEX.test(createForm.slug)) {
      setError('Provide a name and a slug matching ^[a-z0-9](?:[a-z0-9-]{0,98}[a-z0-9])?$')
      return
    }
    setCreating(true)
    try {
      const created = await request<Organisation>('/orgs', {
        method: 'POST',
        body: JSON.stringify({ name: createForm.name.trim(), slug: createForm.slug }),
      })
      setOrgs((rows) => (rows ? [...rows, created] : [created]))
      setCreateForm({ name: '', slug: '' })
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Create failed')
    } finally {
      setCreating(false)
    }
  }

  if (orgs === null) {
    return (
      <div className="flex min-h-[60vh] items-center justify-center text-sm text-gray-500">
        <span className="mr-2 inline-block h-3 w-3 animate-spin rounded-full border-2 border-gray-300 border-t-brand-500" />
        Loading…
      </div>
    )
  }

  return (
    <div className="mx-auto max-w-4xl">
      <div className="mb-8">
        <h1 className="text-2xl font-bold text-gray-900">Organisation Management</h1>
        <p className="mt-1 text-sm text-gray-500">Super admin only. Create, rename, or disable any organisation.</p>
      </div>

      {error && (
        <p className="mb-4 rounded-lg bg-red-50 px-4 py-3 text-sm text-red-700">{error}</p>
      )}

      <section className="mb-8 rounded-xl border border-gray-200 bg-white p-6 shadow-sm">
        <h2 className="mb-4 text-sm font-semibold uppercase tracking-wide text-gray-500">Create new</h2>
        <form onSubmit={handleCreate} className="grid gap-3 sm:grid-cols-[1fr_1fr_auto]">
          <input
            type="text"
            placeholder="Organisation name"
            required
            value={createForm.name}
            onChange={(e) => setCreateForm((f) => ({ ...f, name: e.target.value }))}
            className="rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-brand-500 focus:outline-none focus:ring-1 focus:ring-brand-500"
          />
          <input
            type="text"
            placeholder="slug-like-this"
            required
            value={createForm.slug}
            onChange={(e) => setCreateForm((f) => ({ ...f, slug: e.target.value }))}
            className="rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-brand-500 focus:outline-none focus:ring-1 focus:ring-brand-500"
          />
          <button
            type="submit"
            disabled={creating}
            className="rounded-lg bg-brand-500 px-4 py-2 text-sm font-semibold text-white hover:bg-brand-600 disabled:opacity-60"
          >
            {creating ? 'Creating…' : 'Create'}
          </button>
        </form>
      </section>

      <section className="rounded-xl border border-gray-200 bg-white shadow-sm">
        <table className="w-full text-sm">
          <thead>
            <tr className="border-b border-gray-200 text-left text-xs font-medium uppercase tracking-wide text-gray-500">
              <th className="px-4 py-3">Name</th>
              <th className="px-4 py-3">Slug</th>
              <th className="px-4 py-3">Status</th>
              <th className="px-4 py-3 text-right">Actions</th>
            </tr>
          </thead>
          <tbody>
            {orgs.length === 0 && (
              <tr>
                <td colSpan={4} className="px-4 py-8 text-center text-gray-400">
                  No organisations yet.
                </td>
              </tr>
            )}
            {orgs.map((org) => {
              const isEditing = editing === org.id
              const busy = busyId === org.id
              return (
                <tr key={org.id} className="border-b border-gray-100 last:border-0">
                  <td className="px-4 py-3">
                    {isEditing ? (
                      <input
                        autoFocus
                        type="text"
                        value={draftName}
                        onChange={(e) => setDraftName(e.target.value)}
                        onBlur={() => saveRename(org)}
                        onKeyDown={(e) => {
                          if (e.key === 'Enter') saveRename(org)
                          if (e.key === 'Escape') setEditing(null)
                        }}
                        className="w-full rounded-md border border-gray-300 px-2 py-1 text-sm"
                      />
                    ) : (
                      <button
                        type="button"
                        onClick={() => startRename(org)}
                        className="text-left font-medium text-gray-900 hover:text-brand-600"
                      >
                        {org.name}
                      </button>
                    )}
                  </td>
                  <td className="px-4 py-3 font-mono text-xs text-gray-500">{org.slug}</td>
                  <td className="px-4 py-3">
                    <span
                      className={`rounded-full px-2.5 py-0.5 text-xs font-medium ${
                        org.is_active ? 'bg-green-50 text-green-700' : 'bg-gray-100 text-gray-600'
                      }`}
                    >
                      {org.is_active ? 'Active' : 'Disabled'}
                    </span>
                  </td>
                  <td className="px-4 py-3 text-right">
                    <button
                      type="button"
                      onClick={() => toggleActive(org)}
                      disabled={busy}
                      className={`rounded-md px-3 py-1 text-xs font-medium transition-colors disabled:opacity-60 ${
                        org.is_active
                          ? 'border border-red-200 text-red-700 hover:bg-red-50'
                          : 'border border-green-200 text-green-700 hover:bg-green-50'
                      }`}
                    >
                      {busy ? '…' : org.is_active ? 'Disable' : 'Re-enable'}
                    </button>
                  </td>
                </tr>
              )
            })}
          </tbody>
        </table>
      </section>
    </div>
  )
}
