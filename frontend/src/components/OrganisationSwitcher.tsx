import { useEffect, useRef, useState } from 'react'
import { ACTIVE_ORG_KEY, useApi } from '../hooks/useApi'
import { useIsSuperAdmin } from '../hooks/useRoles'

interface Org {
  id: string
  name: string
}

function readStoredOrg(): Org | null {
  try {
    const raw = localStorage.getItem(ACTIVE_ORG_KEY)
    return raw ? (JSON.parse(raw) as Org) : null
  } catch {
    return null
  }
}

export default function OrganisationSwitcher() {
  const isSuperAdmin = useIsSuperAdmin()
  const { request } = useApi()

  const [orgs, setOrgs] = useState<Org[]>([])
  const [current, setCurrent] = useState<Org | null>(readStoredOrg)
  const [open, setOpen] = useState(false)
  const [switching, setSwitching] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const containerRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    if (!isSuperAdmin) return
    request<Org[]>('/organisations').then(setOrgs).catch(() => {})
  }, [isSuperAdmin, request])

  useEffect(() => {
    if (!open) return
    const onOutsideClick = (e: MouseEvent) => {
      if (containerRef.current && !containerRef.current.contains(e.target as Node)) {
        setOpen(false)
      }
    }
    const onEsc = (e: KeyboardEvent) => {
      if (e.key === 'Escape') setOpen(false)
    }
    document.addEventListener('mousedown', onOutsideClick)
    document.addEventListener('keydown', onEsc)
    return () => {
      document.removeEventListener('mousedown', onOutsideClick)
      document.removeEventListener('keydown', onEsc)
    }
  }, [open])

  if (!isSuperAdmin) return null

  const handleSwitch = async (org: Org) => {
    if (switching || org.id === current?.id) {
      setOpen(false)
      return
    }
    setSwitching(true)
    setError(null)
    try {
      await request('/auth/switch-org', {
        method: 'POST',
        body: JSON.stringify({ org_id: org.id }),
      })
      localStorage.setItem(ACTIVE_ORG_KEY, JSON.stringify(org))
      setCurrent(org)
      setOpen(false)
      window.location.reload()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Switch failed')
      setSwitching(false)
    }
  }

  return (
    <div ref={containerRef} className="relative">
      {/* Trigger */}
      <button
        type="button"
        onClick={() => setOpen((v) => !v)}
        disabled={switching}
        aria-haspopup="listbox"
        aria-expanded={open}
        className="flex items-center gap-2 rounded-lg border border-gray-200 bg-white px-3 py-1.5 text-sm text-gray-700 transition-colors hover:border-gray-300 hover:bg-gray-50 focus:outline-none focus:ring-2 focus:ring-brand-500 focus:ring-offset-1 disabled:cursor-not-allowed disabled:opacity-50"
      >
        {/* Building icon */}
        <svg
          xmlns="http://www.w3.org/2000/svg"
          className="h-4 w-4 shrink-0 text-gray-400"
          fill="none"
          viewBox="0 0 24 24"
          stroke="currentColor"
          strokeWidth={1.75}
          aria-hidden="true"
        >
          <path
            strokeLinecap="round"
            strokeLinejoin="round"
            d="M3 21V7a2 2 0 012-2h4V3h6v2h4a2 2 0 012 2v14M9 21v-6h6v6"
          />
        </svg>

        <span className="max-w-[160px] truncate font-medium">
          {switching ? 'Switching…' : (current?.name ?? 'Select organisation')}
        </span>

        {/* Chevron */}
        <svg
          xmlns="http://www.w3.org/2000/svg"
          className={`h-3.5 w-3.5 shrink-0 text-gray-400 transition-transform ${open ? 'rotate-180' : ''}`}
          fill="none"
          viewBox="0 0 24 24"
          stroke="currentColor"
          strokeWidth={2.5}
          aria-hidden="true"
        >
          <path strokeLinecap="round" strokeLinejoin="round" d="M19 9l-7 7-7-7" />
        </svg>
      </button>

      {/* Dropdown */}
      {open && (
        <div
          role="listbox"
          aria-label="Select organisation"
          className="absolute left-0 top-10 z-50 min-w-[220px] overflow-hidden rounded-xl border border-gray-200 bg-white shadow-lg"
        >
          {orgs.length === 0 ? (
            <p className="px-4 py-3 text-sm text-gray-400">No organisations found</p>
          ) : (
            orgs.map((org) => {
              const isActive = org.id === current?.id
              return (
                <button
                  key={org.id}
                  type="button"
                  role="option"
                  aria-selected={isActive}
                  onClick={() => handleSwitch(org)}
                  className={`flex w-full items-center justify-between px-4 py-2.5 text-left text-sm transition-colors ${
                    isActive
                      ? 'bg-brand-50 font-medium text-brand-700'
                      : 'text-gray-700 hover:bg-gray-50'
                  }`}
                >
                  <span className="truncate">{org.name}</span>

                  {isActive && (
                    <svg
                      xmlns="http://www.w3.org/2000/svg"
                      className="ml-2 h-4 w-4 shrink-0 text-brand-600"
                      fill="none"
                      viewBox="0 0 24 24"
                      stroke="currentColor"
                      strokeWidth={2.5}
                      aria-hidden="true"
                    >
                      <path strokeLinecap="round" strokeLinejoin="round" d="M5 13l4 4L19 7" />
                    </svg>
                  )}
                </button>
              )
            })
          )}

          {/* Super admin badge */}
          <div className="border-t border-gray-100 px-4 py-2">
            <span className="inline-flex items-center gap-1 rounded-full bg-amber-50 px-2 py-0.5 text-xs font-medium text-amber-700">
              <svg
                xmlns="http://www.w3.org/2000/svg"
                className="h-3 w-3"
                fill="currentColor"
                viewBox="0 0 20 20"
                aria-hidden="true"
              >
                <path d="M9.049 2.927c.3-.921 1.603-.921 1.902 0l1.286 3.957a1 1 0 00.95.69h4.162c.969 0 1.371 1.24.588 1.81l-3.37 2.448a1 1 0 00-.364 1.118l1.287 3.957c.3.921-.755 1.688-1.54 1.118l-3.37-2.448a1 1 0 00-1.175 0l-3.37 2.448c-.784.57-1.838-.197-1.539-1.118l1.287-3.957a1 1 0 00-.364-1.118L2.063 9.384c-.783-.57-.38-1.81.588-1.81h4.162a1 1 0 00.95-.69l1.286-3.957z" />
              </svg>
              Super Admin
            </span>
          </div>
        </div>
      )}

      {/* Inline error */}
      {error && (
        <p className="absolute left-0 top-11 mt-1 rounded-lg border border-red-100 bg-red-50 px-3 py-1.5 text-xs text-red-600 shadow-sm">
          {error}
        </p>
      )}
    </div>
  )
}
