import { useEffect, useState } from 'react'
import type { ReactNode } from 'react'
import { ACTIVE_ORG_KEY, useApi } from '../hooks/useApi'

interface OrgItem {
  id: string
  name: string
}

type Phase = 'loading' | 'selecting' | 'ready' | 'error'

// ─── Shared chrome ────────────────────────────────────────────────────────────

function Screen({ children }: { children: ReactNode }) {
  return (
    <div className="flex min-h-screen items-center justify-center bg-gray-50 px-4">
      {children}
    </div>
  )
}

function Card({ children }: { children: ReactNode }) {
  return (
    <div className="w-full max-w-md rounded-2xl bg-white p-10 shadow-lg">
      {children}
    </div>
  )
}

// ─── Loading ──────────────────────────────────────────────────────────────────

function LoadingScreen() {
  return (
    <Screen>
      <div className="h-10 w-10 animate-spin rounded-full border-4 border-brand-500 border-t-transparent" />
    </Screen>
  )
}

// ─── Error ────────────────────────────────────────────────────────────────────

function ErrorScreen({ message }: { message: string | null }) {
  return (
    <Screen>
      <Card>
        <div className="mb-6 flex justify-center">
          <div className="flex h-14 w-14 items-center justify-center rounded-full bg-red-50">
            <svg
              xmlns="http://www.w3.org/2000/svg"
              className="h-7 w-7 text-red-500"
              fill="none"
              viewBox="0 0 24 24"
              stroke="currentColor"
              strokeWidth={1.75}
              aria-hidden="true"
            >
              <path
                strokeLinecap="round"
                strokeLinejoin="round"
                d="M12 9v4m0 4h.01M10.29 3.86L1.82 18a2 2 0 001.71 3h16.94a2 2 0 001.71-3L13.71 3.86a2 2 0 00-3.42 0z"
              />
            </svg>
          </div>
        </div>
        <h2 className="text-center text-lg font-semibold text-gray-900">
          Unable to load organisations
        </h2>
        <p className="mt-2 text-center text-sm text-gray-500">
          {message ?? 'An unexpected error occurred.'}
        </p>
        <button
          type="button"
          onClick={() => window.location.reload()}
          className="mt-6 w-full rounded-lg bg-brand-500 px-4 py-2.5 text-sm font-semibold text-white hover:bg-brand-600 focus:outline-none focus:ring-2 focus:ring-brand-500 focus:ring-offset-2"
        >
          Try again
        </button>
      </Card>
    </Screen>
  )
}

// ─── Org picker ───────────────────────────────────────────────────────────────

interface PickerProps {
  orgs: OrgItem[]
  onSelect: (org: OrgItem) => void
  switching: boolean
  error: string | null
}

function OrgPicker({ orgs, onSelect, switching, error }: PickerProps) {
  return (
    <Screen>
      <Card>
        <div className="mb-8 text-center">
          <h1 className="text-2xl font-bold text-gray-900">Select organisation</h1>
          <p className="mt-2 text-sm text-gray-500">
            Choose the organisation you want to access.
          </p>
        </div>

        <ul className="space-y-2" role="list">
          {orgs.map((org) => (
            <li key={org.id}>
              <button
                type="button"
                onClick={() => onSelect(org)}
                disabled={switching}
                className="flex w-full items-center gap-4 rounded-xl border border-gray-200 px-4 py-3.5 text-left transition-colors hover:border-brand-300 hover:bg-brand-50 focus:outline-none focus:ring-2 focus:ring-brand-500 focus:ring-offset-1 disabled:cursor-not-allowed disabled:opacity-60"
              >
                {/* Building icon */}
                <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-gray-100">
                  <svg
                    xmlns="http://www.w3.org/2000/svg"
                    className="h-5 w-5 text-gray-500"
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
                </span>

                <span className="flex-1 truncate text-sm font-medium text-gray-900">
                  {org.name}
                </span>

                {/* Chevron */}
                <svg
                  xmlns="http://www.w3.org/2000/svg"
                  className="h-4 w-4 shrink-0 text-gray-400"
                  fill="none"
                  viewBox="0 0 24 24"
                  stroke="currentColor"
                  strokeWidth={2}
                  aria-hidden="true"
                >
                  <path strokeLinecap="round" strokeLinejoin="round" d="M9 5l7 7-7 7" />
                </svg>
              </button>
            </li>
          ))}
        </ul>

        {switching && (
          <div className="mt-4 flex items-center justify-center gap-2 text-sm text-gray-500">
            <span className="h-4 w-4 animate-spin rounded-full border-2 border-gray-300 border-t-brand-500" />
            Switching…
          </div>
        )}

        {error && (
          <p className="mt-4 rounded-lg bg-red-50 px-4 py-2.5 text-center text-sm text-red-700">
            {error}
          </p>
        )}
      </Card>
    </Screen>
  )
}

// ─── Gate ─────────────────────────────────────────────────────────────────────

interface OrgGateProps {
  children: ReactNode
}

export default function OrgGate({ children }: OrgGateProps) {
  const { request } = useApi()

  const [phase, setPhase] = useState<Phase>(() =>
    localStorage.getItem(ACTIVE_ORG_KEY) ? 'ready' : 'loading',
  )
  const [orgs, setOrgs] = useState<OrgItem[]>([])
  const [error, setError] = useState<string | null>(null)
  const [switching, setSwitching] = useState(false)

  useEffect(() => {
    // Synchronous initialiser already resolved this — nothing to do.
    if (phase !== 'loading') return

    let cancelled = false

    ;(async () => {
      try {
        const data = await request<OrgItem[]>('/orgs')
        if (cancelled) return

        if (data.length === 0) {
          setError('Your account has no organisations. Contact your administrator.')
          setPhase('error')
        } else if (data.length === 1) {
          // Single org — auto-select, no picker needed.
          await request('/auth/switch-org', {
            method: 'POST',
            body: JSON.stringify({ org_id: data[0].id }),
          })
          if (cancelled) return
          localStorage.setItem(ACTIVE_ORG_KEY, JSON.stringify(data[0]))
          setPhase('ready')
        } else {
          setOrgs(data)
          setPhase('selecting')
        }
      } catch (err) {
        if (cancelled) return
        setError(err instanceof Error ? err.message : 'Could not load organisations.')
        setPhase('error')
      }
    })()

    return () => {
      cancelled = true
    }
  }, [request, phase]) // `request` is stable (useCallback) — this runs once after login

  const handleSelect = async (org: OrgItem) => {
    setSwitching(true)
    setError(null)
    try {
      await request('/auth/switch-org', {
        method: 'POST',
        body: JSON.stringify({ org_id: org.id }),
      })
      localStorage.setItem(ACTIVE_ORG_KEY, JSON.stringify(org))
      setPhase('ready')
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not switch organisation.')
    } finally {
      setSwitching(false)
    }
  }

  if (phase === 'ready') return <>{children}</>
  if (phase === 'loading') return <LoadingScreen />
  if (phase === 'error') return <ErrorScreen message={error} />
  return <OrgPicker orgs={orgs} onSelect={handleSelect} switching={switching} error={error} />
}
