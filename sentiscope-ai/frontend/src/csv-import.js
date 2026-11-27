import Papa from 'papaparse'

export const MAX_CSV_BYTES = 2 * 1024 * 1024
export const MAX_CSV_ROWS = 1000

export function parseReviewCsv(bytes) {
  if (bytes.byteLength > MAX_CSV_BYTES) throw new Error('The original CSV must be 2 MiB or smaller.')
  let source
  try { source = new TextDecoder('utf-8', { fatal: true }).decode(bytes).replace(/^\uFEFF/, '') } catch { throw new Error('The CSV must be UTF-8 encoded.') }
  const parsed = Papa.parse(source, { skipEmptyLines: false, delimiter: ',' })
  if (parsed.errors.length) throw new Error('The CSV could not be parsed. Check its formatting.')
  const headers = parsed.data[0] || []
  if (!headers.length || new Set(headers).size !== headers.length) throw new Error('The CSV headers must be unique.')
  const rows = parsed.data.slice(1)
  if (/[\r\n]$/.test(source) && rows.length && rows[rows.length - 1].length === 1 && rows[rows.length - 1][0] === '') rows.pop()
  if (!rows.length) throw new Error('Add at least one data row to the CSV.')
  if (rows.length > MAX_CSV_ROWS) throw new Error('The CSV can contain at most 1,000 data rows.')
  if (rows.some(row => row.length !== headers.length)) throw new Error('Each row must have the same number of columns as the header.')
  if (rows.some(row => row.every(cell => !cell.trim()))) throw new Error('Remove blank rows from the CSV.')
  return { headers, rows }
}

export function prepareReviewCsv(parsed, columnIndex) {
  if (!Number.isInteger(columnIndex) || columnIndex < 0 || columnIndex >= parsed.headers.length) throw new Error('Select a text column.')
  const values = parsed.rows.map((row, index) => {
    const value = row[columnIndex]
    const trimmed = value.trim()
    if (!trimmed || Array.from(trimmed).length > 5000 || value.includes('\0') || (value.isWellFormed && !value.isWellFormed())) throw new Error(`Row ${index + 2} must contain valid text of 1–5,000 characters in the selected column.`)
    return [value]
  })
  const content = Papa.unparse([['text'], ...values], { delimiter: ',', newline: '\r\n' })
  const size = new TextEncoder().encode(content).byteLength
  if (size > MAX_CSV_BYTES) throw new Error('The transformed CSV must be 2 MiB or smaller. Use a smaller file.')
  return { content, size }
}
