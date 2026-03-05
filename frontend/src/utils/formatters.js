/**
 * Currency and date formatting helpers.
 */

/**
 * Format a monetary amount with currency code and locale-appropriate separators.
 */
export function formatCurrency(amount, currency = 'IDR') {
  if (amount === null || amount === undefined) return '—'
  const num = typeof amount === 'string' ? parseFloat(amount) : amount
  if (isNaN(num)) return '—'

  if (currency === 'IDR') {
    return `IDR ${num.toLocaleString('en-US', { maximumFractionDigits: 0 })}`
  }
  if (currency === 'USD') {
    return `USD ${num.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`
  }
  return `${currency} ${num.toLocaleString()}`
}

/**
 * Format a compact currency amount (e.g., 1.2M, 500K).
 */
export function formatCurrencyCompact(amount, currency = 'IDR') {
  if (amount === null || amount === undefined) return '—'
  const num = typeof amount === 'string' ? parseFloat(amount) : amount
  if (isNaN(num)) return '—'

  const abs = Math.abs(num)
  let formatted
  if (abs >= 1_000_000_000) {
    formatted = (num / 1_000_000_000).toFixed(1) + 'B'
  } else if (abs >= 1_000_000) {
    formatted = (num / 1_000_000).toFixed(1) + 'M'
  } else if (abs >= 1_000) {
    formatted = (num / 1_000).toFixed(1) + 'K'
  } else {
    formatted = num.toFixed(currency === 'USD' ? 2 : 0)
  }

  return `${currency} ${formatted}`
}

/**
 * Format a datetime string for display.
 */
export function formatDate(dateStr) {
  if (!dateStr) return '—'
  const date = new Date(dateStr)
  if (isNaN(date.getTime())) return '—'
  return date.toLocaleDateString('en-US', {
    month: 'short',
    day: 'numeric',
    year: 'numeric',
  })
}

/**
 * Format a datetime string with time.
 */
export function formatDateTime(dateStr) {
  if (!dateStr) return '—'
  const date = new Date(dateStr)
  if (isNaN(date.getTime())) return '—'
  return date.toLocaleString('en-US', {
    month: 'short',
    day: 'numeric',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  })
}

/**
 * Format a percentage.
 */
export function formatPct(value) {
  if (value === null || value === undefined) return '—'
  return `${Number(value).toFixed(1)}%`
}

/**
 * Capitalize a status label for display.
 */
export function formatStatus(status) {
  if (!status) return '—'
  return status
    .replace(/_/g, ' ')
    .replace(/\b\w/g, (c) => c.toUpperCase())
}

/**
 * Get status color classes.
 */
export function getStatusColor(status) {
  switch (status) {
    case 'matched':
      return 'bg-green-100 text-green-800'
    case 'suspicious':
      return 'bg-amber-100 text-amber-800'
    case 'unmatched_internal':
    case 'unmatched_processor':
      return 'bg-red-100 text-red-800'
    default:
      return 'bg-gray-100 text-gray-800'
  }
}

/**
 * Get status icon character.
 */
export function getStatusIcon(status) {
  switch (status) {
    case 'matched': return '\u2713'        // checkmark
    case 'suspicious': return '\u26A0'     // warning
    case 'unmatched_internal':
    case 'unmatched_processor': return '\u2717' // x mark
    default: return '?'
  }
}

/**
 * Format payment method for display.
 */
export function formatPaymentMethod(method) {
  const map = {
    card: 'Card',
    e_wallet: 'E-Wallet',
    bank_transfer: 'Bank Transfer',
  }
  return map[method] || method || '—'
}

/**
 * Format processor name for display.
 */
export function formatProcessor(source) {
  const map = {
    internal: 'Internal',
    tokopay: 'TokoPay',
    danalink: 'DanaLink',
    payasia: 'PayAsia',
    globalcard: 'GlobalCard',
  }
  return map[source] || source || '—'
}
