import { useAuth0 } from '@auth0/auth0-react'
import { useCallback } from 'react'

const BASE_URL = import.meta.env.VITE_API_BASE_URL ?? ''

export function useApi() {
  const { getAccessTokenSilently } = useAuth0()

  const request = useCallback(
    async <T>(path: string, init?: RequestInit): Promise<T> => {
      const token = await getAccessTokenSilently()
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
    [getAccessTokenSilently],
  )

  return { request }
}
