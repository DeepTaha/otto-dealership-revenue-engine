import { useEffect, useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import { useAuth0 } from '@auth0/auth0-react'
import { useApi } from '../hooks/useApi'
import { usePermissions } from '../hooks/usePermissions'
import ConfirmModal from '../components/ConfirmModal'

type Role = 'admin' | 'editor' | 'viewer'
type EffectiveRole = Role | 'super_admin'

const ADMIN_ROLES: ReadonlySet<EffectiveRole> = new Set(['admin', 'super_admin'])

interface Organisation {
  id: string
  name: string
  slug: string
  is_active: boolean
  created_at: string
  role: EffectiveRole | null
}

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

interface StatCard {
  label: string
  value?: number | string
  pending?: boolean
}

const WEEK_MS = 7 * 24 * 60 * 60 * 1000

export default function Dashboard() {
  const { request } = useApi()
  const { logout } = useAuth0()
  const { permissions } = usePermissions()
  const canInvite = permissions.includes('users:invite')
  const canManage = permissions.includes('manage:users')
  const [org, setOrg] = useState<Organisation | null>(null)
  const [role, setRole] = useState<EffectiveRole | null>(null)
  const [members, setMembers] = useState<Member[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [viewMember, setViewMember] = useState<Member | null>(null)
  const [deleteMember, setDeleteMember] = useState<Member | null>(null)

  useEffect(() => {
    let cancelled = false
    ;(async () => {
      try {
        const myOrg = await request<Organisation>('/orgs/current')
        const myRole = myOrg.role ?? null
        if (!myRole || !ADMIN_ROLES.has(myRole)) {
          if (!cancelled) {
            setOrg(myOrg)
            setRole(myRole)
            setLoading(false)
          }
          return
        }
        const memberList = await request<Member[]>('/users')
        if (!cancelled) {
          setOrg(myOrg)
          setRole(myRole)
          setMembers(memberList)
          setLoading(false)
        }
      } catch (e) {
        if (!cancelled) {
          setError(e instanceof Error ? e.message : 'Failed to load dashboard')
          setLoading(false)
        }
      }
    })()
    return () => {
      cancelled = true
    }
  }, [request])

  const stats = useMemo(() => {
    const adminCount = members.filter((m) => m.role === 'admin').length
    const editorCount = members.filter((m) => m.role === 'editor').length
    const viewerCount = members.filter((m) => m.role === 'viewer').length
    const activeCount = members.filter((m) => m.is_active).length
    const cutoff = Date.now() - WEEK_MS
    const newThisWeek = members.filter((m) => new Date(m.joined_at).getTime() >= cutoff).length
    return { adminCount, editorCount, viewerCount, activeCount, newThisWeek }
  }, [members])

  const sortedMembers = useMemo(
    () => [...members].sort((a, b) => +new Date(b.joined_at) - +new Date(a.joined_at)),
    [members],
  )

  if (loading) return <CenteredMessage text="Loading dashboard…" />
  if (error) return <CenteredMessage text={error} tone="error" />
  if (!role || !ADMIN_ROLES.has(role)) return <ForbiddenCard onSignOut={() => logout({ logoutParams: { returnTo: window.location.origin } })} />

  const realCards: StatCard[] = [
    { label: 'Total Members', value: members.length },
    { label: 'Admins', value: stats.adminCount },
    { label: 'Active Members', value: stats.activeCount },
    { label: 'New This Week', value: stats.newThisWeek },
  ]
  const pendingCards: StatCard[] = [
    { label: 'Active Conversations', pending: true },
    { label: 'Bookings This Month', pending: true },
    { label: 'Messages Sent', pending: true },
    { label: 'Escalations', pending: true },
  ]

  return (
    <div>
      <div className="mb-8 flex flex-wrap items-center gap-3">
        <h1 className="text-2xl font-bold text-gray-900">Users</h1>
        {org && (
          <>
            <span className="text-sm text-gray-500">· {org.name}</span>
            <span
              className={`rounded-full px-2.5 py-0.5 text-xs font-medium ${
                org.is_active ? 'bg-green-50 text-green-700' : 'bg-gray-100 text-gray-600'
              }`}
            >
              {org.is_active ? 'Active' : 'Inactive'}
            </span>
          </>
        )}
        {canInvite && (
          <Link
            to="/users"
            className="ml-auto rounded-lg bg-brand-500 px-4 py-2 text-sm font-semibold text-white hover:bg-brand-600"
          >
            Invite User
          </Link>
        )}
      </div>

      <SectionHeading>Overview</SectionHeading>
      <CardGrid cards={realCards} />

      <SectionHeading className="mt-8">Role distribution</SectionHeading>
      <RoleBar
        admin={stats.adminCount}
        editor={stats.editorCount}
        viewer={stats.viewerCount}
        total={members.length}
      />

      <SectionHeading className="mt-8">Engagement (backend pending)</SectionHeading>
      <CardGrid cards={pendingCards} />

      <SectionHeading className="mt-8">Members</SectionHeading>
      <MembersTable
        members={sortedMembers}
        canManage={canManage}
        onView={setViewMember}
        onDelete={setDeleteMember}
      />

      {viewMember && (
        <ViewMemberModal member={viewMember} orgName={org?.name ?? null} onClose={() => setViewMember(null)} />
      )}

      <ConfirmModal
        open={!!deleteMember}
        title="Remove member"
        description={
          deleteMember && (
            <>
              Remove <strong>{deleteMember.display_name || deleteMember.email}</strong> from{' '}
              <strong>{org?.name ?? 'this organisation'}</strong>? This cannot be undone.
            </>
          )
        }
        confirmLabel="Remove"
        destructive
        onClose={() => setDeleteMember(null)}
        onConfirm={async () => {
          if (!deleteMember) return
          await request<void>(`/users/${deleteMember.user_id}`, { method: 'DELETE' })
          setMembers((prev) => prev.filter((m) => m.user_id !== deleteMember.user_id))
          setDeleteMember(null)
        }}
      />
    </div>
  )
}

function CardGrid({ cards }: { cards: StatCard[] }) {
  return (
    <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
      {cards.map(({ label, value, pending }) => (
        <div key={label} className="rounded-xl border border-gray-200 bg-white p-6 shadow-sm">
          <div className="flex items-center justify-between">
            <p className="text-sm font-medium text-gray-500">{label}</p>
            {pending && (
              <span className="rounded-full bg-amber-50 px-2 py-0.5 text-[10px] font-medium uppercase tracking-wide text-amber-700">
                Pending
              </span>
            )}
          </div>
          <p className="mt-2 text-3xl font-bold text-gray-900">{pending ? '—' : value}</p>
        </div>
      ))}
    </div>
  )
}

function RoleBar({
  admin,
  editor,
  viewer,
  total,
}: {
  admin: number
  editor: number
  viewer: number
  total: number
}) {
  if (total === 0) {
    return (
      <div className="rounded-xl border border-gray-200 bg-white p-6 text-sm text-gray-500 shadow-sm">
        No members yet.
      </div>
    )
  }
  const segments = [
    { key: 'admin', count: admin, color: 'bg-brand-500', label: 'Admin' },
    { key: 'editor', count: editor, color: 'bg-brand-300', label: 'Editor' },
    { key: 'viewer', count: viewer, color: 'bg-gray-300', label: 'Viewer' },
  ]
  return (
    <div className="rounded-xl border border-gray-200 bg-white p-6 shadow-sm">
      <div className="flex h-3 overflow-hidden rounded-full bg-gray-100">
        {segments.map((s) =>
          s.count > 0 ? (
            <div
              key={s.key}
              className={s.color}
              style={{ width: `${(s.count / total) * 100}%` }}
              title={`${s.label}: ${s.count}`}
            />
          ) : null,
        )}
      </div>
      <div className="mt-4 flex flex-wrap gap-4 text-xs text-gray-600">
        {segments.map((s) => (
          <div key={s.key} className="flex items-center gap-2">
            <span className={`h-2.5 w-2.5 rounded-full ${s.color}`} />
            <span>
              {s.label} <span className="font-semibold text-gray-900">{s.count}</span>
            </span>
          </div>
        ))}
      </div>
    </div>
  )
}

function MembersTable({
  members,
  canManage,
  onView,
  onDelete,
}: {
  members: Member[]
  canManage: boolean
  onView: (m: Member) => void
  onDelete: (m: Member) => void
}) {
  if (members.length === 0) {
    return (
      <div className="rounded-xl border border-gray-200 bg-white p-6 text-sm text-gray-500 shadow-sm">
        No members yet.
      </div>
    )
  }
  return (
    <div className="overflow-hidden rounded-xl border border-gray-200 bg-white shadow-sm">
      <table className="min-w-full divide-y divide-gray-200 text-sm">
        <thead className="bg-gray-50 text-left text-xs font-semibold uppercase tracking-wide text-gray-500">
          <tr>
            <th className="px-6 py-3">Name</th>
            <th className="px-6 py-3">Email</th>
            <th className="px-6 py-3">Role</th>
            <th className="px-6 py-3">Status</th>
            <th className="px-6 py-3">Joined</th>
            {canManage && <th className="px-6 py-3 text-right">Actions</th>}
          </tr>
        </thead>
        <tbody className="divide-y divide-gray-100">
          {members.map((m) => (
            <tr key={m.user_id}>
              <td className="px-6 py-3 font-medium text-gray-900">
                {m.display_name ?? '—'}
              </td>
              <td className="px-6 py-3 text-gray-600">{m.email}</td>
              <td className="px-6 py-3">
                <RolePill role={m.role} />
              </td>
              <td className="px-6 py-3">
                <span className="inline-flex items-center gap-1.5 text-gray-600">
                  <span
                    className={`h-2 w-2 rounded-full ${
                      m.is_active ? 'bg-green-500' : 'bg-gray-300'
                    }`}
                  />
                  {m.is_active ? 'Active' : 'Inactive'}
                </span>
              </td>
              <td className="px-6 py-3 text-gray-500">
                {new Date(m.joined_at).toLocaleDateString()}
              </td>
              {canManage && (
                <td className="px-6 py-3">
                  <div className="flex items-center justify-end gap-1">
                    <IconButton title="View details" onClick={() => onView(m)}>
                      <EyeIcon />
                    </IconButton>
                    <Link
                      to={`/user/${m.user_id}`}
                      title="Edit member"
                      aria-label="Edit member"
                      className="rounded-md p-2 text-gray-500 transition-colors hover:bg-gray-100 hover:text-brand-600"
                    >
                      <PencilIcon />
                    </Link>
                    <IconButton title="Remove member" onClick={() => onDelete(m)} danger>
                      <TrashIcon />
                    </IconButton>
                  </div>
                </td>
              )}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

function IconButton({
  children,
  title,
  onClick,
  danger,
}: {
  children: React.ReactNode
  title: string
  onClick: () => void
  danger?: boolean
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      title={title}
      aria-label={title}
      className={`rounded-md p-2 text-gray-500 transition-colors hover:bg-gray-100 ${
        danger ? 'hover:text-red-600' : 'hover:text-brand-600'
      }`}
    >
      {children}
    </button>
  )
}

function EyeIcon() {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" className="h-4 w-4" aria-hidden="true">
      <path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z" />
      <circle cx="12" cy="12" r="3" />
    </svg>
  )
}

function PencilIcon() {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" className="h-4 w-4" aria-hidden="true">
      <path d="M12 20h9" />
      <path d="M16.5 3.5a2.121 2.121 0 0 1 3 3L7 19l-4 1 1-4 12.5-12.5z" />
    </svg>
  )
}

function TrashIcon() {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" className="h-4 w-4" aria-hidden="true">
      <polyline points="3 6 5 6 21 6" />
      <path d="M19 6l-2 14a2 2 0 0 1-2 2H9a2 2 0 0 1-2-2L5 6" />
      <path d="M10 11v6M14 11v6" />
      <path d="M9 6V4a2 2 0 0 1 2-2h2a2 2 0 0 1 2 2v2" />
    </svg>
  )
}

function ViewMemberModal({
  member,
  orgName,
  onClose,
}: {
  member: Member
  orgName: string | null
  onClose: () => void
}) {
  useEffect(() => {
    const onEsc = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose()
    }
    document.addEventListener('keydown', onEsc)
    return () => document.removeEventListener('keydown', onEsc)
  }, [onClose])

  const initial = (member.display_name || member.email).charAt(0).toUpperCase()

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4"
      onClick={onClose}
    >
      <div
        role="dialog"
        aria-modal="true"
        onClick={(e) => e.stopPropagation()}
        className="w-full max-w-md rounded-xl border border-gray-200 bg-white p-6 shadow-2xl"
      >
        <div className="mb-4 flex items-center gap-3">
          <div className="flex h-12 w-12 shrink-0 items-center justify-center overflow-hidden rounded-full bg-brand-500 text-base font-semibold text-white">
            {member.avatar_url ? (
              <img src={member.avatar_url} alt="" className="h-full w-full object-cover" />
            ) : (
              initial
            )}
          </div>
          <div className="min-w-0 flex-1">
            <p className="truncate text-base font-semibold text-gray-900">
              {member.display_name || '—'}
            </p>
            <p className="truncate text-xs text-gray-500">{member.email}</p>
          </div>
        </div>

        <dl className="space-y-2 border-t border-gray-100 pt-3 text-sm">
          <DetailRow label="Role" value={<RolePill role={member.role} />} />
          <DetailRow
            label="Status"
            value={
              <span className="inline-flex items-center gap-1.5 text-gray-700">
                <span
                  className={`h-2 w-2 rounded-full ${member.is_active ? 'bg-green-500' : 'bg-gray-300'}`}
                />
                {member.is_active ? 'Active' : 'Inactive'}
              </span>
            }
          />
          {orgName && <DetailRow label="Organisation" value={orgName} />}
          <DetailRow label="Joined" value={new Date(member.joined_at).toLocaleString()} />
          {member.last_synced_at && (
            <DetailRow label="Last synced" value={new Date(member.last_synced_at).toLocaleString()} />
          )}
          <DetailRow
            label="User ID"
            value={<span className="break-all font-mono text-xs text-gray-600">{member.user_id}</span>}
          />
        </dl>

        <div className="mt-6 flex justify-end">
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg border border-gray-300 px-4 py-2 text-sm font-medium text-gray-700 hover:bg-gray-50"
          >
            Close
          </button>
        </div>
      </div>
    </div>
  )
}

function DetailRow({ label, value }: { label: string; value: React.ReactNode }) {
  return (
    <div className="flex items-start justify-between gap-3">
      <dt className="text-xs font-medium uppercase tracking-wide text-gray-500">{label}</dt>
      <dd className="text-right text-gray-800">{value}</dd>
    </div>
  )
}

function RolePill({ role }: { role: Role }) {
  const styles: Record<Role, string> = {
    admin: 'bg-brand-50 text-brand-700',
    editor: 'bg-blue-50 text-blue-700',
    viewer: 'bg-gray-100 text-gray-700',
  }
  return (
    <span className={`rounded-full px-2.5 py-0.5 text-xs font-medium capitalize ${styles[role]}`}>
      {role}
    </span>
  )
}

function SectionHeading({ children, className = '' }: { children: React.ReactNode; className?: string }) {
  return <h2 className={`mb-4 text-sm font-semibold uppercase tracking-wide text-gray-500 ${className}`}>{children}</h2>
}

function CenteredMessage({ text, tone = 'info' }: { text: string; tone?: 'info' | 'error' }) {
  const color = tone === 'error' ? 'text-red-600' : 'text-gray-500'
  return (
    <div className={`rounded-xl border border-dashed border-gray-300 bg-white p-12 text-center text-sm ${color}`}>
      {text}
    </div>
  )
}

function ForbiddenCard({ onSignOut }: { onSignOut: () => void }) {
  return (
    <div className="mx-auto max-w-md rounded-xl border border-gray-200 bg-white p-8 text-center shadow-sm">
      <h1 className="text-xl font-bold text-gray-900">Admin access required</h1>
      <p className="mt-2 text-sm text-gray-500">
        This page is only available to admins of this organisation. Contact your administrator if you
        believe this is a mistake.
      </p>
      <button
        type="button"
        onClick={onSignOut}
        className="mt-6 rounded-lg bg-brand-500 px-4 py-2 text-sm font-semibold text-white hover:bg-brand-600"
      >
        Sign out
      </button>
    </div>
  )
}
