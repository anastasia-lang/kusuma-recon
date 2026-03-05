import axios from 'axios'

const api = axios.create({
  baseURL: '/api',
  timeout: 30000,
})

// Health check
export const healthCheck = () => api.get('/health')

// Upload
export const uploadFile = (file, source) => {
  const formData = new FormData()
  formData.append('file', file)
  formData.append('source', source)
  return api.post('/upload', formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
  })
}

export const loadSeedData = () => api.post('/upload/seed')

// Reconciliation
export const runReconciliation = () => api.post('/reconciliation/run')
export const getReconciliationResults = (params) => api.get('/reconciliation/results', { params })
export const getReconciliationSummary = () => api.get('/reconciliation/summary')

// Transactions
export const getTransactions = (params) => api.get('/transactions', { params })
export const getTransaction = (id) => api.get(`/transactions/${id}`)
export const getComparison = (id) => api.get(`/transactions/${id}/comparison`)

export default api
