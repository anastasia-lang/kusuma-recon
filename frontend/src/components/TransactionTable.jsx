import {
  formatCurrency,
  formatDate,
  formatStatus,
  getStatusColor,
  getStatusIcon,
  formatProcessor,
  formatPaymentMethod,
} from '../utils/formatters'

export default function TransactionTable({
  results,
  onSelectTransaction,
  onPageChange,
  currentPage,
}) {
  if (!results || !results.items || results.items.length === 0) {
    return (
      <div className="bg-white rounded-xl border border-gray-200 p-12 text-center text-gray-500">
        No reconciliation results found. Run reconciliation first.
      </div>
    )
  }

  const { items, total, pages, per_page } = results

  return (
    <div className="bg-white rounded-xl border border-gray-200 overflow-hidden">
      <div className="overflow-x-auto">
        <table className="w-full text-sm">
          <thead className="bg-gray-50 border-b border-gray-200">
            <tr>
              <th className="px-4 py-3 text-left font-medium text-gray-600">Status</th>
              <th className="px-4 py-3 text-left font-medium text-gray-600">Internal ID</th>
              <th className="px-4 py-3 text-left font-medium text-gray-600">Processor</th>
              <th className="px-4 py-3 text-left font-medium text-gray-600">Processor Ref</th>
              <th className="px-4 py-3 text-right font-medium text-gray-600">Amount</th>
              <th className="px-4 py-3 text-left font-medium text-gray-600">Payment</th>
              <th className="px-4 py-3 text-left font-medium text-gray-600">Date</th>
              <th className="px-4 py-3 text-left font-medium text-gray-600">Match Method</th>
              <th className="px-4 py-3 text-right font-medium text-gray-600">Confidence</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-gray-100">
            {items.map((item) => {
              const internalRec = item.internal_record
              const processorRec = item.processor_record
              const primaryRec = internalRec || processorRec

              const rowBg =
                item.status === 'matched'
                  ? 'hover:bg-green-50'
                  : item.status === 'suspicious'
                  ? 'hover:bg-amber-50'
                  : 'hover:bg-red-50'

              return (
                <tr
                  key={item.id}
                  className={`cursor-pointer transition-colors ${rowBg}`}
                  onClick={() => {
                    const txId = internalRec?.id || processorRec?.id
                    if (txId) onSelectTransaction(txId)
                  }}
                >
                  <td className="px-4 py-3">
                    <span
                      className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-xs font-medium ${getStatusColor(
                        item.status
                      )}`}
                    >
                      <span>{getStatusIcon(item.status)}</span>
                      {formatStatus(item.status)}
                    </span>
                  </td>
                  <td className="px-4 py-3 font-mono text-xs text-gray-700">
                    {internalRec?.source_id || '—'}
                  </td>
                  <td className="px-4 py-3 text-gray-600">
                    {processorRec ? formatProcessor(processorRec.source) : '—'}
                  </td>
                  <td className="px-4 py-3 font-mono text-xs text-gray-500">
                    {processorRec?.processor_ref
                      ? processorRec.processor_ref.length > 20
                        ? processorRec.processor_ref.slice(0, 20) + '...'
                        : processorRec.processor_ref
                      : '—'}
                  </td>
                  <td className="px-4 py-3 text-right font-mono text-gray-700">
                    {primaryRec
                      ? formatCurrency(primaryRec.amount_gross, primaryRec.currency)
                      : '—'}
                  </td>
                  <td className="px-4 py-3 text-gray-600">
                    {primaryRec ? formatPaymentMethod(primaryRec.payment_method) : '—'}
                  </td>
                  <td className="px-4 py-3 text-gray-600">
                    {primaryRec ? formatDate(primaryRec.transaction_time) : '—'}
                  </td>
                  <td className="px-4 py-3 text-xs text-gray-500">
                    {item.match_method
                      ? item.match_method.replace(/_/g, ' ')
                      : '—'}
                  </td>
                  <td className="px-4 py-3 text-right text-gray-600">
                    {item.confidence > 0
                      ? `${(item.confidence * 100).toFixed(0)}%`
                      : '—'}
                  </td>
                </tr>
              )
            })}
          </tbody>
        </table>
      </div>

      {/* Pagination */}
      {pages > 1 && (
        <div className="flex items-center justify-between px-4 py-3 border-t border-gray-200 bg-gray-50">
          <p className="text-sm text-gray-600">
            Showing {(currentPage - 1) * per_page + 1}–
            {Math.min(currentPage * per_page, total)} of {total}
          </p>
          <div className="flex gap-1">
            <button
              onClick={() => onPageChange(currentPage - 1)}
              disabled={currentPage <= 1}
              className="px-3 py-1 text-sm border rounded hover:bg-white disabled:opacity-50 disabled:cursor-not-allowed"
            >
              Prev
            </button>
            {Array.from({ length: Math.min(pages, 7) }, (_, i) => {
              let pageNum
              if (pages <= 7) {
                pageNum = i + 1
              } else if (currentPage <= 4) {
                pageNum = i + 1
              } else if (currentPage >= pages - 3) {
                pageNum = pages - 6 + i
              } else {
                pageNum = currentPage - 3 + i
              }
              return (
                <button
                  key={pageNum}
                  onClick={() => onPageChange(pageNum)}
                  className={`px-3 py-1 text-sm border rounded ${
                    pageNum === currentPage
                      ? 'bg-indigo-600 text-white border-indigo-600'
                      : 'hover:bg-white'
                  }`}
                >
                  {pageNum}
                </button>
              )
            })}
            <button
              onClick={() => onPageChange(currentPage + 1)}
              disabled={currentPage >= pages}
              className="px-3 py-1 text-sm border rounded hover:bg-white disabled:opacity-50 disabled:cursor-not-allowed"
            >
              Next
            </button>
          </div>
        </div>
      )}
    </div>
  )
}
