import {
  BarChart, Bar, XAxis, YAxis, Tooltip, Legend, ResponsiveContainer,
} from 'recharts'
import { formatProcessor } from '../utils/formatters'

export default function ProcessorBreakdown({ byProcessor }) {
  if (!byProcessor || Object.keys(byProcessor).length === 0) return null

  const data = Object.entries(byProcessor).map(([proc, stats]) => ({
    name: formatProcessor(proc),
    Matched: stats.matched || 0,
    Unmatched: stats.unmatched || 0,
    Suspicious: stats.suspicious || 0,
  }))

  return (
    <div className="bg-white rounded-xl border border-gray-200 p-5">
      <h3 className="text-sm font-semibold text-gray-700 mb-4">
        Match Rate by Processor
      </h3>
      <ResponsiveContainer width="100%" height={200}>
        <BarChart data={data} layout="vertical" margin={{ left: 20 }}>
          <XAxis type="number" />
          <YAxis type="category" dataKey="name" width={90} tick={{ fontSize: 12 }} />
          <Tooltip />
          <Legend />
          <Bar dataKey="Matched" stackId="a" fill="#22c55e" />
          <Bar dataKey="Suspicious" stackId="a" fill="#f59e0b" />
          <Bar dataKey="Unmatched" stackId="a" fill="#ef4444" />
        </BarChart>
      </ResponsiveContainer>
    </div>
  )
}
