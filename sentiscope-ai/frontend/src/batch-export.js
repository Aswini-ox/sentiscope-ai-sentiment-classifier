import Papa from 'papaparse'

export function batchSummary(items) {
  const counts = { positive: 0, neutral: 0, negative: 0 }
  for (const item of items) counts[item.sentiment] += 1
  return counts
}
function safeCell(value) {
  return typeof value === 'string' && (/^[\t\r\n]/.test(value) || /^[\s]*[=+\-@]/.test(value)) ? `'${value}` : value
}
export function classifiedCsv(items) {
  const fields = ['id', 'text', 'sentiment', 'decision_score', 'important_words', 'source', 'created_at', 'model_version']
  const data = items.map(item => fields.map(field => safeCell(field === 'important_words' ? JSON.stringify(item.important_words) : item[field] ?? '')))
  return '\uFEFF' + Papa.unparse({ fields, data }, { newline: '\r\n' })
}
export function summaryCsv(items) {
  const counts = batchSummary(items)
  const data = ['positive', 'neutral', 'negative'].map(sentiment => [sentiment, counts[sentiment], items.length ? Number((counts[sentiment] / items.length * 100).toFixed(2)) : 0])
  data.push(['total', items.length, items.length ? 100 : 0])
  return '\uFEFF' + Papa.unparse({ fields: ['sentiment', 'count', 'percentage'], data }, { newline: '\r\n' })
}
export function downloadCsv(content, name) {
  const url = URL.createObjectURL(new Blob([content], { type: 'text/csv;charset=utf-8' }))
  const link = document.createElement('a')
  link.href = url
  link.download = name
  document.body.appendChild(link)
  link.click()
  link.remove()
  setTimeout(() => URL.revokeObjectURL(url), 1000)
}
