import { useAuth0 } from '@auth0/auth0-react'

// Must match AUTH0_ROLES_CLAIM in backend settings (default: https://myapp.com/roles)
const ROLES_CLAIM = 'http://localhost:5173/roles'

export function useRoles(): string[] {
  const { user } = useAuth0()
  return (user?.[ROLES_CLAIM] as string[] | undefined) ?? []
}

export function useIsSuperAdmin(): boolean {
  return useRoles().includes('super_admin')
}
