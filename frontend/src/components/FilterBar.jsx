export default function FilterBar({ filters, onChange }) {
  return (
    <div className="bg-white rounded-xl border border-gray-200 p-4">
      <div className="flex flex-wrap gap-3 items-end">
        {/* Status filter */}
        <div className="flex flex-col">
          <label className="text-xs font-medium text-gray-500 mb-1">Status</label>
          <select
            value={filters.status}
            onChange={(e) => onChange({ status: e.target.value })}
            className="border border-gray-300 rounded-lg px-3 py-2 text-sm bg-white focus:ring-2 focus:ring-indigo-500 focus:border-indigo-500"
          >
            <option value="">All</option>
            <option value="matched">Matched</option>
            <option value="suspicious">Suspicious</option>
            <option value="unmatched_internal">Unmatched (Internal)</option>
            <option value="unmatched_processor">Unmatched (Processor)</option>
          </select>
        </div>

        {/* Processor filter */}
        <div className="flex flex-col">
          <label className="text-xs font-medium text-gray-500 mb-1">Processor</label>
          <select
            value={filters.source}
            onChange={(e) => onChange({ source: e.target.value })}
            className="border border-gray-300 rounded-lg px-3 py-2 text-sm bg-white focus:ring-2 focus:ring-indigo-500 focus:border-indigo-500"
          >
            <option value="">All</option>
            <option value="tokopay">TokoPay</option>
            <option value="danalink">DanaLink</option>
            <option value="payasia">PayAsia</option>
            <option value="globalcard">GlobalCard</option>
          </select>
        </div>

        {/* Payment Method filter */}
        <div className="flex flex-col">
          <label className="text-xs font-medium text-gray-500 mb-1">Payment Method</label>
          <select
            value={filters.payment_method}
            onChange={(e) => onChange({ payment_method: e.target.value })}
            className="border border-gray-300 rounded-lg px-3 py-2 text-sm bg-white focus:ring-2 focus:ring-indigo-500 focus:border-indigo-500"
          >
            <option value="">All</option>
            <option value="card">Card</option>
            <option value="e_wallet">E-Wallet</option>
            <option value="bank_transfer">Bank Transfer</option>
          </select>
        </div>

        {/* Date range */}
        <div className="flex flex-col">
          <label className="text-xs font-medium text-gray-500 mb-1">Date From</label>
          <input
            type="date"
            value={filters.date_from}
            onChange={(e) => onChange({ date_from: e.target.value })}
            className="border border-gray-300 rounded-lg px-3 py-2 text-sm focus:ring-2 focus:ring-indigo-500 focus:border-indigo-500"
          />
        </div>
        <div className="flex flex-col">
          <label className="text-xs font-medium text-gray-500 mb-1">Date To</label>
          <input
            type="date"
            value={filters.date_to}
            onChange={(e) => onChange({ date_to: e.target.value })}
            className="border border-gray-300 rounded-lg px-3 py-2 text-sm focus:ring-2 focus:ring-indigo-500 focus:border-indigo-500"
          />
        </div>

        {/* Search */}
        <div className="flex flex-col flex-1 min-w-[200px]">
          <label className="text-xs font-medium text-gray-500 mb-1">Search</label>
          <input
            type="text"
            placeholder="Search by ID, merchant, ARN..."
            value={filters.search}
            onChange={(e) => onChange({ search: e.target.value })}
            className="border border-gray-300 rounded-lg px-3 py-2 text-sm focus:ring-2 focus:ring-indigo-500 focus:border-indigo-500"
          />
        </div>

        {/* Clear */}
        <button
          onClick={() =>
            onChange({
              status: '',
              source: '',
              date_from: '',
              date_to: '',
              search: '',
              payment_method: '',
            })
          }
          className="px-3 py-2 text-sm text-gray-600 hover:text-gray-900 hover:bg-gray-100 rounded-lg transition-colors"
        >
          Clear
        </button>
      </div>
    </div>
  )
}
