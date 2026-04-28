import { useAuth0 } from '@auth0/auth0-react'

const stats = [
  { label: 'Active Conversations', value: '—' },
  { label: 'Bookings This Month', value: '—' },
  { label: 'Messages Sent', value: '—' },
  { label: 'Escalations', value: '—' },
]

export default function Dashboard() {
  const { user } = useAuth0()

  return (
    <div>
      <div className="mb-8">
        <h1 className="text-2xl font-bold text-gray-900">
          Welcome back{user?.name ? `, ${user.name}` : ''}
        </h1>
        <p className="mt-1 text-sm text-gray-500">
          Here's an overview of your dealership's revenue engine.
        </p>
      </div>

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {stats.map(({ label, value }) => (
          <div
            key={label}
            className="rounded-xl border border-gray-200 bg-white p-6 shadow-sm"
          >
            <p className="text-sm font-medium text-gray-500">{label}</p>
            <p className="mt-2 text-3xl font-bold text-gray-900">{value}</p>
          </div>
        ))}
      </div>

      <div className="mt-8 rounded-xl border border-dashed border-gray-300 bg-white p-12 text-center">
        <p className="text-sm text-gray-400">
          Connect your data sources to start seeing live metrics.
        </p>
      </div>
    </div>
  )
}
