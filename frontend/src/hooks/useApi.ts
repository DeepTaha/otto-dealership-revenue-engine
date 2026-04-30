import { useAuth0 } from '@auth0/auth0-react'
import { useCallback } from 'react'

const BASE_URL = import.meta.env.VITE_API_BASE_URL ?? ''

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
  const { getAccessTokenSilently } = useAuth0()

  const request = useCallback(
    async <T>(path: string, init?: RequestInit): Promise<T> => {
      const token = await getAccessTokenSilently()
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
      return res.json() as Promise<T>
    },
    [getAccessTokenSilently],
  )

  return { request }
}
