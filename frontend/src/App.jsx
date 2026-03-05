import { useState, useEffect, useCallback } from 'react'
import Dashboard from './components/Dashboard'
import FileUpload from './components/FileUpload'
import { healthCheck } from './api/client'

export default function App() {
  const [showUpload, setShowUpload] = useState(false)
  const [refreshKey, setRefreshKey] = useState(0)
  const [backendOk, setBackendOk] = useState(null)

  useEffect(() => {
    healthCheck()
      .then(() => setBackendOk(true))
      .catch(() => setBackendOk(false))
  }, [])

  const handleDataLoaded = useCallback(() => {
    setShowUpload(false)
    setRefreshKey((k) => k + 1)
  }, [])

  return (
    <div className="min-h-screen bg-gray-50">
      {/* Header */}
      <header className="bg-white border-b border-gray-200 px-6 py-4">
        <div className="max-w-7xl mx-auto flex items-center justify-between">
          <div>
            <h1 className="text-xl font-semibold text-gray-900">
              Kusuma Reconciliation Dashboard
            </h1>
            <p className="text-sm text-gray-500">
              Transaction matching across payment processors
            </p>
          </div>
          <div className="flex items-center gap-3">
            {backendOk === false && (
              <span className="text-xs text-red-600 bg-red-50 px-2 py-1 rounded">
                Backend offline
              </span>
            )}
            {backendOk === true && (
              <span className="text-xs text-green-600 bg-green-50 px-2 py-1 rounded">
                Connected
              </span>
            )}
            <button
              onClick={() => setShowUpload(!showUpload)}
              className="px-4 py-2 bg-indigo-600 text-white text-sm font-medium rounded-lg hover:bg-indigo-700 transition-colors"
            >
              {showUpload ? 'Close Upload' : 'Upload Data'}
            </button>
          </div>
        </div>
      </header>

      {/* Main Content */}
      <main className="max-w-7xl mx-auto px-6 py-6">
        {showUpload && (
          <div className="mb-6">
            <FileUpload onDataLoaded={handleDataLoaded} />
          </div>
        )}
        <Dashboard key={refreshKey} />
      </main>
    </div>
  )
}
