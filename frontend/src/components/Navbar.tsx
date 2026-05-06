import { useEffect, useRef, useState } from 'react'
import { Link, NavLink, useNavigate } from 'react-router-dom'
import { useAuth0 } from '@auth0/auth0-react'
import { usePermissions } from '../hooks/usePermissions'
import { useIsSuperAdmin } from '../hooks/useRoles'
import OrganisationSwitcher from './OrganisationSwitcher'

interface NavItem {
  to: string
  label: string
  permission?: string
  superAdminOnly?: boolean
}

const navItems: NavItem[] = [
  { to: '/analytics', label: 'Analytics', permission: 'analytics:view' },
  { to: '/queue', label: 'Queue', permission: 'queue:view' },
  { to: '/user', label: 'User', permission: 'users:view' },
  { to: '/admin/organisations', label: 'Organisations', superAdminOnly: true },
]

export default function Navbar() {
  const { user, logout } = useAuth0()
   const { can, isLoading: permsLoading } = usePermissions()
  const isSuperAdmin = useIsSuperAdmin()
  const navigate = useNavigate()
  const [open, setOpen] = useState(false)
  const popRef = useRef<HTMLDivElement>(null)

  const displayName = user?.name || user?.email || 'User'
  const initial = displayName.charAt(0).toUpperCase()
  const visibleNavItems = navItems.filter((item) => {
    if (item.superAdminOnly) return isSuperAdmin
    if (item.permission) return !permsLoading && can(item.permission)
    return true
  })

  useEffect(() => {
    if (!open) return
    const onClickOutside = (e: MouseEvent) => {
      if (popRef.current && !popRef.current.contains(e.target as Node)) setOpen(false)
    }
    const onEsc = (e: KeyboardEvent) => {
      if (e.key === 'Escape') setOpen(false)
    }
    document.addEventListener('mousedown', onClickOutside)
    document.addEventListener('keydown', onEsc)
    return () => {
      document.removeEventListener('mousedown', onClickOutside)
      document.removeEventListener('keydown', onEsc)
    }
  }, [open])

  return (
    <header className="border-b border-gray-200 bg-white">
      <div className="flex h-16 items-center justify-between px-4 sm:px-6 lg:px-8">
        <div className="flex items-center gap-8">
          <Link to="/user" className="text-lg font-semibold text-brand-600">
            Otto Revenue Engine
          </Link>
          <nav className="hidden gap-1 sm:flex">
            {visibleNavItems.map(({ to, label }) => (
              <NavLink
                key={to}
                to={to}
                className={({ isActive }) =>
                  `rounded-md px-3 py-2 text-sm font-medium transition-colors ${
                    isActive
                      ? 'bg-brand-50 text-brand-700'
                      : 'text-gray-600 hover:bg-gray-100 hover:text-gray-900'
                  }`
                }
              >
                {label}
              </NavLink>
            ))}
          </nav>
        </div>

        <div className="flex items-center gap-3">
          <OrganisationSwitcher />

          <div ref={popRef} className="relative">
          <button
            type="button"
            onClick={() => setOpen((v) => !v)}
            aria-label="Open profile menu"
            aria-haspopup="menu"
            aria-expanded={open}
            title={displayName}
            className="flex h-9 w-9 items-center justify-center overflow-hidden rounded-full bg-brand-500 text-sm font-semibold text-white hover:bg-brand-600 focus:outline-none focus:ring-2 focus:ring-brand-500 focus:ring-offset-2"
          >
            {user?.picture ? (
              <img src={user.picture} alt="" className="h-full w-full object-cover" />
            ) : (
              initial
            )}
          </button>

          {open && (
            <div
              role="menu"
              className="absolute right-0 top-12 z-50 w-56 overflow-hidden rounded-xl border border-gray-200 bg-white shadow-lg"
            >
              <div className="border-b border-gray-100 px-4 py-3">
                <p className="truncate text-sm font-semibold text-gray-900">{displayName}</p>
                {user?.email && (
                  <p className="truncate text-xs text-gray-500">{user.email}</p>
                )}
              </div>
              <button
                type="button"
                role="menuitem"
                onClick={() => {
                  setOpen(false)
                  navigate('/profile')
                }}
                className="block w-full px-4 py-2.5 text-left text-sm text-gray-700 hover:bg-gray-50"
              >
                Profile
              </button>
              <button
                type="button"
                role="menuitem"
                onClick={() => {
                  setOpen(false)
                  logout({ logoutParams: { returnTo: window.location.origin + '/login' } })
                }}
                className="block w-full border-t border-gray-100 px-4 py-2.5 text-left text-sm text-gray-700 hover:bg-gray-50"
              >
                Sign out
              </button>
            </div>
          )}
          </div>
        </div>
      </div>
    </header>
  )
}
