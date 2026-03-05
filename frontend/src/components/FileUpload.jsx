import { useState, useRef } from 'react'
import { uploadFile, loadSeedData } from '../api/client'

const SOURCE_OPTIONS = [
  { value: 'internal', label: 'Kusuma Internal' },
  { value: 'tokopay', label: 'TokoPay' },
  { value: 'danalink', label: 'DanaLink' },
  { value: 'payasia', label: 'PayAsia' },
  { value: 'globalcard', label: 'GlobalCard' },
]

export default function FileUpload({ onDataLoaded }) {
  const [source, setSource] = useState('internal')
  const [uploading, setUploading] = useState(false)
  const [seedLoading, setSeedLoading] = useState(false)
  const [result, setResult] = useState(null)
  const [error, setError] = useState(null)
  const [dragOver, setDragOver] = useState(false)
  const fileRef = useRef(null)

  const handleUpload = async (file) => {
    if (!file) return
    setUploading(true)
    setError(null)
    setResult(null)
    try {
      const res = await uploadFile(file, source)
      setResult(res.data)
      if (res.data.records_stored > 0) {
        onDataLoaded?.()
      }
    } catch (e) {
      setError(e.response?.data?.detail || 'Upload failed')
    } finally {
      setUploading(false)
    }
  }

  const handleSeedData = async () => {
    setSeedLoading(true)
    setError(null)
    setResult(null)
    try {
      const res = await loadSeedData()
      setResult(res.data)
      onDataLoaded?.()
    } catch (e) {
      setError(e.response?.data?.detail || 'Failed to load seed data')
    } finally {
      setSeedLoading(false)
    }
  }

  const handleDrop = (e) => {
    e.preventDefault()
    setDragOver(false)
    const file = e.dataTransfer.files[0]
    handleUpload(file)
  }

  return (
    <div className="bg-white rounded-xl border border-gray-200 p-6">
      <h3 className="text-sm font-semibold text-gray-700 mb-4">Upload Transaction Data</h3>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* File upload area */}
        <div>
          <div className="flex items-center gap-3 mb-3">
            <label className="text-xs font-medium text-gray-500">Source Type</label>
            <select
              value={source}
              onChange={(e) => setSource(e.target.value)}
              className="border border-gray-300 rounded-lg px-3 py-1.5 text-sm bg-white"
            >
              {SOURCE_OPTIONS.map((opt) => (
                <option key={opt.value} value={opt.value}>
                  {opt.label}
                </option>
              ))}
            </select>
          </div>

          <div
            onDragOver={(e) => {
              e.preventDefault()
              setDragOver(true)
            }}
            onDragLeave={() => setDragOver(false)}
            onDrop={handleDrop}
            onClick={() => fileRef.current?.click()}
            className={`border-2 border-dashed rounded-xl p-8 text-center cursor-pointer transition-colors ${
              dragOver
                ? 'border-indigo-400 bg-indigo-50'
                : 'border-gray-300 hover:border-gray-400'
            }`}
          >
            <input
              ref={fileRef}
              type="file"
              accept=".csv,.json"
              className="hidden"
              onChange={(e) => handleUpload(e.target.files[0])}
            />
            <p className="text-sm text-gray-600">
              {uploading ? (
                <span className="text-indigo-600">Uploading...</span>
              ) : (
                <>
                  Drag & drop a file here, or <span className="text-indigo-600 font-medium">click to browse</span>
                </>
              )}
            </p>
            <p className="text-xs text-gray-400 mt-1">CSV or JSON files</p>
          </div>
        </div>

        {/* Quick seed data */}
        <div className="flex flex-col justify-center items-center border rounded-xl p-6 bg-gray-50">
          <p className="text-sm text-gray-600 mb-3 text-center">
            Load pre-generated test data with one click
          </p>
          <button
            onClick={handleSeedData}
            disabled={seedLoading}
            className="px-6 py-2 bg-indigo-600 text-white text-sm font-medium rounded-lg hover:bg-indigo-700 disabled:opacity-50 transition-colors"
          >
            {seedLoading ? 'Loading...' : 'Load Test Data'}
          </button>
          <p className="text-xs text-gray-400 mt-2">
            500 transactions across 5 data sources
          </p>
        </div>
      </div>

      {/* Feedback */}
      {error && (
        <div className="mt-4 bg-red-50 border border-red-200 rounded-lg p-3 text-sm text-red-700">
          {error}
        </div>
      )}
      {result && !result.files && (
        <div className="mt-4 bg-green-50 border border-green-200 rounded-lg p-3 text-sm text-green-700">
          Uploaded {result.records_stored} records from {result.filename} ({result.source})
          {result.errors?.length > 0 && (
            <p className="text-xs text-red-600 mt-1">{result.errors.length} errors</p>
          )}
        </div>
      )}
      {result && result.files && (
        <div className="mt-4 bg-green-50 border border-green-200 rounded-lg p-3 text-sm text-green-700">
          Loaded {result.total_records_stored} total records from {result.files.length} files
          <ul className="mt-1 text-xs space-y-0.5">
            {result.files.map((f) => (
              <li key={f.filename}>
                {f.source}: {f.records_stored} records from {f.filename}
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  )
}
