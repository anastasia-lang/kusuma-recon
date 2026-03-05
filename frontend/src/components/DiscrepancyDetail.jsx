import { useState, useEffect } from 'react'
import { getComparison } from '../api/client'
import {
  formatCurrency,
  formatDateTime,
  formatStatus,
  formatProcessor,
  formatPaymentMethod,
  getStatusColor,
} from '../utils/formatters'

export default function DiscrepancyDetail({ txId, onClose }) {
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)

  useEffect(() => {
    setLoading(true)
    setError(null)
    getComparison(txId)
      .then((res) => setData(res.data))
      .catch((e) => setError(e.response?.data?.detail || 'Failed to load comparison'))
      .finally(() => setLoading(false))
  }, [txId])

  if (loading) {
    return (
      <div className="fixed inset-0 bg-black/50 z-50 flex items-center justify-center" onClick={onClose}>
        <div className="bg-white rounded-xl p-8" onClick={(e) => e.stopPropagation()}>
          <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-indigo-600 mx-auto" />
        </div>
      </div>
    )
  }

  if (error) {
    return (
      <div className="fixed inset-0 bg-black/50 z-50 flex items-center justify-center" onClick={onClose}>
        <div className="bg-white rounded-xl p-8 max-w-md" onClick={(e) => e.stopPropagation()}>
          <p className="text-red-600 text-sm">{error}</p>
          <button onClick={onClose} className="mt-4 text-sm text-gray-500 hover:text-gray-700">
            Close
          </button>
        </div>
      </div>
    )
  }

  if (!data) return null

  const { internal_record: int, processor_record: proc, discrepancies, confidence, match_method, status, suggested_reason } = data

  const fields = [
    { label: 'Transaction ID', intVal: int?.source_id, procVal: proc?.source_id },
    { label: 'Source', intVal: 'Internal (Kusuma)', procVal: proc ? formatProcessor(proc.source) : '—' },
    {
      label: 'Amount (Gross)',
      intVal: int ? formatCurrency(int.amount_gross, int.currency) : '—',
      procVal: proc ? formatCurrency(proc.amount_gross, proc.currency) : '—',
      discField: 'amount',
    },
    {
      label: 'Fee',
      intVal: int?.fee ? formatCurrency(int.fee, int.currency) : '—',
      procVal: proc?.fee ? formatCurrency(proc.fee, proc.currency) : '—',
    },
    {
      label: 'Amount (Net)',
      intVal: int?.amount_net ? formatCurrency(int.amount_net, int.currency) : '—',
      procVal: proc?.amount_net ? formatCurrency(proc.amount_net, proc.currency) : '—',
    },
    {
      label: 'Status',
      intVal: int ? formatStatus(int.status) : '—',
      procVal: proc ? formatStatus(proc.status) : '—',
      discField: 'status',
    },
    {
      label: 'Transaction Time',
      intVal: int ? formatDateTime(int.transaction_time) : '—',
      procVal: proc ? formatDateTime(proc.transaction_time) : '—',
      discField: 'timestamp',
    },
    {
      label: 'Settlement Time',
      intVal: int?.settlement_time ? formatDateTime(int.settlement_time) : '—',
      procVal: proc?.settlement_time ? formatDateTime(proc.settlement_time) : '—',
    },
    {
      label: 'Payment Method',
      intVal: int ? formatPaymentMethod(int.payment_method) : '—',
      procVal: proc ? formatPaymentMethod(proc.payment_method) : '—',
    },
    {
      label: 'Merchant',
      intVal: int?.merchant_id || '—',
      procVal: proc?.merchant_id || '—',
      discField: 'merchant',
    },
    { label: 'ARN', intVal: int?.arn || '—', procVal: proc?.arn || '—' },
  ]

  const discMap = {}
  if (discrepancies) {
    for (const d of discrepancies) {
      discMap[d.field] = d
    }
  }

  return (
    <div className="fixed inset-0 bg-black/50 z-50 flex items-center justify-center p-4" onClick={onClose}>
      <div
        className="bg-white rounded-xl shadow-xl max-w-3xl w-full max-h-[90vh] overflow-y-auto"
        onClick={(e) => e.stopPropagation()}
      >
        {/* Header */}
        <div className="border-b border-gray-200 px-6 py-4 flex items-center justify-between">
          <div>
            <h2 className="text-lg font-semibold text-gray-900">
              Transaction Comparison
            </h2>
            <p className="text-sm text-gray-500 mt-0.5">
              {int?.source_id || proc?.source_id || `#${txId}`}
            </p>
          </div>
          <div className="flex items-center gap-3">
            {match_method && (
              <span className="text-xs text-gray-500 bg-gray-100 px-2 py-1 rounded">
                {match_method.replace(/_/g, ' ')}
              </span>
            )}
            <span className={`text-xs font-medium px-2 py-1 rounded-full ${getStatusColor(status)}`}>
              {formatStatus(status)}
            </span>
            {confidence > 0 && (
              <span className="text-xs text-gray-500">
                {(confidence * 100).toFixed(0)}% confidence
              </span>
            )}
            <button
              onClick={onClose}
              className="text-gray-400 hover:text-gray-600 text-xl leading-none"
            >
              &times;
            </button>
          </div>
        </div>

        {/* Comparison Table */}
        <div className="px-6 py-4">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-gray-200">
                <th className="py-2 text-left font-medium text-gray-600 w-1/4">Field</th>
                <th className="py-2 text-left font-medium text-gray-600 w-[30%]">Internal (Kusuma)</th>
                <th className="py-2 text-left font-medium text-gray-600 w-[30%]">
                  Processor{proc ? ` (${formatProcessor(proc.source)})` : ''}
                </th>
                <th className="py-2 text-center font-medium text-gray-600 w-[10%]">Delta</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-100">
              {fields.map(({ label, intVal, procVal, discField }) => {
                const disc = discField ? discMap[discField] : null
                const hasIssue = !!disc
                const rowClass = hasIssue
                  ? disc.severity === 'high'
                    ? 'bg-red-50'
                    : disc.severity === 'medium'
                    ? 'bg-amber-50'
                    : 'bg-yellow-50'
                  : ''

                return (
                  <tr key={label} className={rowClass}>
                    <td className="py-2 text-gray-600 font-medium">{label}</td>
                    <td className="py-2 text-gray-800 font-mono text-xs">
                      {intVal || '—'}
                    </td>
                    <td className="py-2 text-gray-800 font-mono text-xs">
                      {procVal || '—'}
                    </td>
                    <td className="py-2 text-center">
                      {hasIssue ? (
                        <span
                          className={`text-xs font-medium ${
                            disc.severity === 'high'
                              ? 'text-red-600'
                              : disc.severity === 'medium'
                              ? 'text-amber-600'
                              : 'text-yellow-600'
                          }`}
                        >
                          {disc.delta || '\u26A0'}
                        </span>
                      ) : intVal !== '—' && procVal !== '—' && intVal === procVal ? (
                        <span className="text-green-500 text-xs">{'\u2713'}</span>
                      ) : null}
                    </td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>

        {/* Discrepancies Summary */}
        {discrepancies && discrepancies.length > 0 && (
          <div className="px-6 py-4 border-t border-gray-200 bg-gray-50">
            <h3 className="text-sm font-semibold text-gray-700 mb-2">
              Discrepancies Found
            </h3>
            <ul className="space-y-1">
              {discrepancies.map((d, i) => (
                <li key={i} className="flex items-start gap-2 text-sm">
                  <span
                    className={`mt-0.5 w-2 h-2 rounded-full shrink-0 ${
                      d.severity === 'high'
                        ? 'bg-red-500'
                        : d.severity === 'medium'
                        ? 'bg-amber-500'
                        : 'bg-yellow-500'
                    }`}
                  />
                  <span className="text-gray-700">
                    <span className="font-medium capitalize">{d.field}</span>: {d.internal_value} vs{' '}
                    {d.processor_value}
                    {d.delta && <span className="text-gray-500 ml-1">({d.delta})</span>}
                  </span>
                </li>
              ))}
            </ul>
          </div>
        )}

        {/* Suggested Reason */}
        {suggested_reason && (
          <div className="px-6 py-3 border-t border-gray-200">
            <p className="text-xs text-gray-500">
              <span className="font-medium">Match reason:</span> {suggested_reason}
            </p>
          </div>
        )}
      </div>
    </div>
  )
}
