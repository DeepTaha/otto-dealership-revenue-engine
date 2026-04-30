import { useEffect, useRef } from 'react'
import './employee-dashboard.css'
import bodyHtml from './employee-dashboard.body'
import scriptSource from './employee-dashboard.script'

export default function EmployeeDashboard() {
  const ref = useRef<HTMLDivElement>(null)

  useEffect(() => {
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
      console.warn('Employee dashboard script error:', e)
    }
  }, [])

  return (
    <div
      ref={ref}
      className="employee-dashboard"
      dangerouslySetInnerHTML={{ __html: bodyHtml }}
    />
  )
}
