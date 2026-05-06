import { useEffect, useState } from 'react'
import { useAuth0 } from '@auth0/auth0-react'

interface State {
  permissions: string[]
  isLoading: boolean
}

function decodeJwtPayload(token: string): unknown {
  const part = token.split('.')[1] ?? ''
  const padded = part
    .replace(/-/g, '+')
    .replace(/_/g, '/')
    .padEnd(part.length + ((4 - (part.length % 4)) % 4), '=')
  try {
    return JSON.parse(atob(padded))
  } catch {
    return null
  }
}

/**
 * Reads the `permissions` array from the Auth0 access token. Requires RBAC
 * + "Add Permissions in the Access Token" enabled on the API in Auth0.
 * Without those, the array is empty and gated UI fails closed.
 */
export function usePermissions(): State {
  const { getAccessTokenSilently, isAuthenticated, isLoading: authLoading } = useAuth0()
  const [state, setState] = useState<State>({ permissions: [], isLoading: true })

  useEffect(() => {
    if (authLoading) return
    if (!isAuthenticated) {
      setState({ permissions: [], isLoading: false })
      return
    }
    let cancelled = false
    ;(async () => {
      try {
        const token = await getAccessTokenSilently()
        const payload = decodeJwtPayload(token) as { permissions?: unknown }
        const perms = Array.isArray(payload?.permissions) ? (payload.permissions as string[]) : []
        console.log('Auth0 permissions:', perms) // Debug: Log what permissions we actually get
        if (!cancelled) setState({ permissions: perms, isLoading: false })
      } catch {
        if (!cancelled) setState({ permissions: [], isLoading: false })
      }
    })()
    return () => {
      cancelled = true
    }
  }, [authLoading, isAuthenticated, getAccessTokenSilently])

  return state
}

export function hasPermission(permissions: string[], required: string): boolean {
  return permissions.includes(required)
}
