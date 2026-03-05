import { useState, useEffect, useCallback } from 'react'
import SummaryCards from './SummaryCards'
import ProcessorBreakdown from './ProcessorBreakdown'
import FilterBar from './FilterBar'
import TransactionTable from './TransactionTable'
import DiscrepancyDetail from './DiscrepancyDetail'
import {
  getReconciliationSummary,
  getReconciliationResults,
  runReconciliation,
} from '../api/client'

export default function Dashboard() {
  const [summary, setSummary] = useState(null)
  const [results, setResults] = useState(null)
  const [loading, setLoading] = useState(true)
  const [reconRunning, setReconRunning] = useState(false)
  const [selectedTxId, setSelectedTxId] = useState(null)
  const [filters, setFilters] = useState({
    status: '',
    source: '',
    date_from: '',
    date_to: '',
    search: '',
    payment_method: '',
    page: 1,
    per_page: 20,
  })
  const [error, setError] = useState(null)

  const fetchSummary = useCallback(async () => {
    try {
      const res = await getReconciliationSummary()
      setSummary(res.data)
    } catch (e) {
      // No results yet is ok
      setSummary(null)
    }
  }, [])

  const fetchResults = useCallback(async () => {
    try {
      const params = {}
      if (filters.status) params.status = filters.status
      params.page = filters.page
      params.per_page = filters.per_page
      const res = await getReconciliationResults(params)
      setResults(res.data)
    } catch (e) {
      setResults(null)
    }
  }, [filters])

  useEffect(() => {
    setLoading(true)
    Promise.all([fetchSummary(), fetchResults()]).finally(() => setLoading(false))
  }, [fetchSummary, fetchResults])

  const handleRunReconciliation = async () => {
    setReconRunning(true)
    setError(null)
    try {
      await runReconciliation()
      await fetchSummary()
      await fetchResults()
    } catch (e) {
      setError(e.response?.data?.detail || 'Failed to run reconciliation')
    } finally {
      setReconRunning(false)
    }
  }

  const handleFilterChange = (newFilters) => {
    setFilters((prev) => ({ ...prev, ...newFilters, page: 1 }))
  }

  const handlePageChange = (page) => {
    setFilters((prev) => ({ ...prev, page }))
  }

  const hasData = summary && (summary.total_internal > 0 || summary.total_processor > 0)
  const hasResults = summary && summary.matched > 0

  return (
    <div className="space-y-6">
      {/* Run Reconciliation */}
      <div className="flex items-center justify-between">
        <div>
          {!hasData && !loading && (
            <p className="text-sm text-gray-500">
              No data loaded. Click "Upload Data" to get started, or load the seed data.
            </p>
          )}
        </div>
        <button
          onClick={handleRunReconciliation}
          disabled={reconRunning || !hasData}
          className="px-4 py-2 bg-emerald-600 text-white text-sm font-medium rounded-lg hover:bg-emerald-700 disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
        >
          {reconRunning ? 'Running...' : 'Run Reconciliation'}
        </button>
      </div>

      {error && (
        <div className="bg-red-50 border border-red-200 rounded-lg p-3 text-sm text-red-700">
          {error}
        </div>
      )}

      {/* Loading state */}
      {loading && (
        <div className="flex justify-center py-12">
          <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-indigo-600" />
        </div>
      )}

      {/* Summary Cards */}
      {!loading && hasResults && (
        <>
          <SummaryCards summary={summary} />
          <ProcessorBreakdown byProcessor={summary.by_processor} />
        </>
      )}

      {/* Filters + Table */}
      {!loading && hasResults && (
        <>
          <FilterBar filters={filters} onChange={handleFilterChange} />
          <TransactionTable
            results={results}
            onSelectTransaction={setSelectedTxId}
            onPageChange={handlePageChange}
            currentPage={filters.page}
          />
        </>
      )}

      {/* Discrepancy Detail Modal */}
      {selectedTxId && (
        <DiscrepancyDetail
          txId={selectedTxId}
          onClose={() => setSelectedTxId(null)}
        />
      )}
    </div>
  )
}
