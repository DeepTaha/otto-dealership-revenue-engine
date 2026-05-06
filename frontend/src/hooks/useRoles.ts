import { useAuth0 } from '@auth0/auth0-react'

// Must match AUTH0_ROLES_CLAIM in backend settings (default: https://myapp.com/roles)
const ROLES_CLAIM = 'http://localhost:5173/roles'

export function useRoles(): string[] {
  const { user } = useAuth0()
  // Always return an array (even if user is not authenticated)
  const roles = (user?.[ROLES_CLAIM] as string[] | undefined) ?? []
  return roles
}

export function useIsSuperAdmin(): boolean {
  const roles = useRoles()
  return roles.includes('super_admin')
}

export function useCanCreateOrgs(): boolean {
  const roles = useRoles()
  return roles.includes('super_admin') || roles.includes('create:orgs')
}
