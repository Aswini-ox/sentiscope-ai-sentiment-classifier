import axios from 'axios'

export const api = axios.create({ baseURL: import.meta.env.VITE_API_BASE_URL || '/api', timeout: 60000 })
export function errorMessage(error) {
  const detail = error?.response?.data?.detail
  return typeof detail === 'string' ? detail : error?.message === 'Unexpected backend response.' ? error.message : error?.response ? `Request failed (${error.response.status}). Please try again.` : 'Cannot connect to the backend. Check that the server is running and try again.'
}
export async function downloadReport(format, filters = {}) {
  const response = await api.get(`/reports/${format}`, { params: filters, responseType: 'blob' })
  const expected = format === 'pdf' ? 'application/pdf' : 'text/csv'
  if (!String(response.headers['content-type'] || '').includes(expected)) throw new Error('Unexpected backend response.')
  const url = URL.createObjectURL(response.data)
  const link = document.createElement('a')
  link.href = url
  link.download = `sentiscope-report-${new Date().toISOString().slice(0, 10)}.${format}`
  document.body.appendChild(link)
  link.click()
  link.remove()
  setTimeout(() => URL.revokeObjectURL(url), 1000)
}
export const dateTime = value => value ? new Date(value).toLocaleString(undefined, { dateStyle: 'medium', timeStyle: 'short' }) : '—'
export const shortDate = value => value ? new Date(`${value}T00:00:00Z`).toLocaleDateString(undefined, { month: 'short', day: 'numeric', timeZone: 'UTC' }) : '—'
export const score = value => typeof value === 'number' && Number.isFinite(value) ? value.toFixed(2) : '—'
export const percent = (part, total) => total ? `${Math.round((part / total) * 100)}%` : '—'
