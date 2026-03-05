import { formatPct, formatCurrencyCompact } from '../utils/formatters'

export default function SummaryCards({ summary }) {
  if (!summary) return null

  const cards = [
    {
      label: 'Total Internal',
      value: summary.total_internal,
      subtitle: `${summary.total_processor} processor records`,
      color: 'bg-blue-50 border-blue-200 text-blue-800',
      iconBg: 'bg-blue-100',
    },
    {
      label: 'Matched',
      value: summary.matched,
      subtitle: formatPct(summary.match_rate_pct) + ' match rate',
      color: 'bg-green-50 border-green-200 text-green-800',
      iconBg: 'bg-green-100',
    },
    {
      label: 'Unmatched',
      value: summary.unmatched_internal + summary.unmatched_processor,
      subtitle: `${summary.unmatched_internal} internal, ${summary.unmatched_processor} processor`,
      color: 'bg-red-50 border-red-200 text-red-800',
      iconBg: 'bg-red-100',
    },
    {
      label: 'Suspicious',
      value: summary.suspicious,
      subtitle: formatCurrencyCompact(summary.total_value_suspicious, 'IDR') + ' total value',
      color: 'bg-amber-50 border-amber-200 text-amber-800',
      iconBg: 'bg-amber-100',
    },
  ]

  return (
    <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
      {cards.map((card) => (
        <div
          key={card.label}
          className={`rounded-xl border p-5 ${card.color}`}
        >
          <p className="text-sm font-medium opacity-75">{card.label}</p>
          <p className="text-3xl font-bold mt-1">
            {card.value.toLocaleString()}
          </p>
          <p className="text-xs mt-1 opacity-60">{card.subtitle}</p>
        </div>
      ))}
    </div>
  )
}
