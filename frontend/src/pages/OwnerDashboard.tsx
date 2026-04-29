import { useEffect, useRef } from 'react'
import { Navigate } from 'react-router-dom'
import './owner-dashboard.css'
import bodyHtml from './owner-dashboard.body'
import scriptSource from './owner-dashboard.script'
import { usePermissions } from '../hooks/usePermissions'

const REQUIRED_PERMISSION = 'analytics:view'

export default function OwnerDashboard() {
  const ref = useRef<HTMLDivElement>(null)
  const { permissions, isLoading } = usePermissions()
  const allowed = permissions.includes(REQUIRED_PERMISSION)

  useEffect(() => {
    if (!allowed) return
    const root = ref.current
    if (!root) return
    const scoped = new Function(
      'root',
      `const document = {
        querySelector: (s) => root.querySelector(s),
        querySelectorAll: (s) => root.querySelectorAll(s),
        addEventListener: (...args) => root.addEventListener(...args),
        removeEventListener: (...args) => root.removeEventListener(...args),
        getElementById: (id) => root.querySelector('#' + id),
      };
      ${scriptSource}`,
    )
    try {
      scoped(root)
    } catch (e) {
      console.warn('Owner dashboard script error:', e)
    }
  }, [allowed])

  if (isLoading) {
    return (
      <div className="flex min-h-[60vh] items-center justify-center text-sm text-gray-500">
        <span className="mr-2 inline-block h-3 w-3 animate-spin rounded-full border-2 border-gray-300 border-t-brand-500" />
        Loading…
      </div>
    )
  }

  if (!allowed) {
    return <Navigate to="/user" replace />
  }

  return (
    <div
      ref={ref}
      className="owner-dashboard"
      dangerouslySetInnerHTML={{ __html: bodyHtml }}
    />
  )
}
