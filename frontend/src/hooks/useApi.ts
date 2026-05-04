import { useAuth0 } from '@auth0/auth0-react'
import { useCallback } from 'react'

const BASE_URL = import.meta.env.VITE_API_BASE_URL ?? ''
const audience = import.meta.env.VITE_AUTH0_AUDIENCE
const scope = 'openid profile email'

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
      const res = await fetch(`${BASE_URL}${path}`, {
        ...init,
        headers: {
          'Content-Type': 'application/json',
          Authorization: `Bearer ${token}`,
          ...init?.headers,
        },
      })
      if (!res.ok) {
        const text = await res.text()
        throw new Error(text || `HTTP ${res.status}`)
      }
      return res.json() as Promise<T>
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
