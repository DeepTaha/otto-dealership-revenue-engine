import { useEffect, useState } from 'react'
import { useAuth0 } from '@auth0/auth0-react'
import { useIsSuperAdmin } from './useRoles'

interface TokenState {
  permissions: string[]
  isLoading: boolean
}

interface State extends TokenState {
  can: (perm: string) => boolean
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
  const isSuperAdmin = useIsSuperAdmin()
  const [state, setState] = useState<TokenState>({ permissions: [], isLoading: true })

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

  return {
    permissions: state.permissions,
    isLoading: state.isLoading,
    can: (perm: string) => isSuperAdmin || state.permissions.includes(perm),
  }
}

export function hasPermission(permissions: string[], required: string): boolean {
  return permissions.includes(required)
}
