import { useAuth0 } from '@auth0/auth0-react'
import { useCallback } from 'react'

const BASE_URL = import.meta.env.VITE_API_BASE_URL ?? ''
const audience = import.meta.env.VITE_AUTH0_AUDIENCE
const scope = 'openid profile email'

// Shared key used by OrganisationSwitcher to persist the active org
export const ACTIVE_ORG_KEY = 'otto_active_org'

export function getActiveOrgId(): string | null {
  try {
    const raw = localStorage.getItem(ACTIVE_ORG_KEY)
    return raw ? (JSON.parse(raw) as { id: string }).id : null
  } catch {
    return null
  }
}

export function useApi() {
  const { getAccessTokenSilently, loginWithRedirect } = useAuth0()

  const request = useCallback(
    async <T>(path: string, init?: RequestInit): Promise<T> => {
let token: string
      try {
        token = await getAccessTokenSilently({
          authorizationParams: {
            audience,
            scope,
          },
        })
      } catch (error) {
        if (isInteractiveAuthRequired(error)) {
          await loginWithRedirect({
            appState: { returnTo: window.location.pathname + window.location.search },
            authorizationParams: {
              audience,
              scope,
            },
          })
        }
        throw error
      }
      const orgId = getActiveOrgId()
      const res = await fetch(`${BASE_URL}${path}`, {
        credentials: 'include',
        ...init,
        headers: {
          'Content-Type': 'application/json',
          Authorization: `Bearer ${token}`,
          // Forward active org so the backend cookie fallback (X-Org-Id) works
          // even when the httpOnly cookie isn't readable by JS.
          ...(orgId ? { 'X-Org-Id': orgId } : {}),
          ...init?.headers,
        },
      })
      if (!res.ok) {
        const text = await res.text()
        throw new Error(text || `HTTP ${res.status}`)
      }
      if (res.status === 204 || res.headers.get('content-length') === '0') {
        return undefined as T
      }
      const text = await res.text()
      return (text ? JSON.parse(text) : undefined) as T
    },
    [getAccessTokenSilently, loginWithRedirect],
  )

  return { request }
}

function isInteractiveAuthRequired(error: unknown): boolean {
  if (!error || typeof error !== 'object') return false
  const authError = error as { error?: string; message?: string }
  return (
    authError.error === 'consent_required' ||
    authError.error === 'login_required' ||
    authError.error === 'interaction_required' ||
    authError.message === 'Consent required'
  )
}
