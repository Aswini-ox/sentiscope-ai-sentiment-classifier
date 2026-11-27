import test from 'node:test'
import assert from 'node:assert/strict'
import Papa from 'papaparse'
import { MAX_CSV_BYTES, parseReviewCsv, prepareReviewCsv } from '../src/csv-import.js'

const encode = value => new TextEncoder().encode(value)

test('previews arbitrary headers and sends only the chosen column', () => {
  const file = parseReviewCsv(encode('\uFEFFid,review body,private\r\n1,"Soft, nice fabric",secret\r\n2,"Mixed\nfeelings",hidden\r\n'))
  assert.deepEqual(file.headers, ['id', 'review body', 'private'])
  assert.equal(file.rows.length, 2)
  const result = prepareReviewCsv(file, 1)
  const parsed = Papa.parse(result.content, { header: true })
  assert.deepEqual(parsed.meta.fields, ['text'])
  assert.deepEqual(parsed.data.map(row => row.text), ['Soft, nice fabric', 'Mixed\nfeelings'])
  assert.ok(!result.content.includes('secret') && !result.content.includes('hidden'))
  assert.equal(result.size, encode(result.content).byteLength)
})

test('allows unique unnamed headers and UTF-8 text', () => {
  const file = parseReviewCsv(encode(',feedback\n1,café'))
  assert.deepEqual(file.headers, ['', 'feedback'])
  assert.equal(Papa.parse(prepareReviewCsv(file, 1).content).data[1][0], 'café')
})

test('rejects invalid encoding, malformed files, duplicate headers and blank rows', () => {
  assert.throws(() => parseReviewCsv(new Uint8Array([0xff])), /UTF-8/)
  assert.throws(() => parseReviewCsv(encode('a,a\nx,y')), /unique/)
  assert.throws(() => parseReviewCsv(encode('a,b\nx')), /columns/)
  assert.throws(() => parseReviewCsv(encode('a\n"unterminated')), /parsed/)
  assert.throws(() => parseReviewCsv(encode('a\n""')), /blank/)
  assert.throws(() => parseReviewCsv(encode('a,b\nx,y\n\n')), /columns|blank/)
})

test('validates both file sizes, row count and selected text', () => {
  assert.throws(() => parseReviewCsv(new Uint8Array(MAX_CSV_BYTES + 1)), /original/)
  assert.throws(() => parseReviewCsv(encode('a\n' + Array(1001).fill('x').join('\n'))), /1,000/)
  assert.throws(() => prepareReviewCsv(parseReviewCsv(encode('a,b\nx,  ')), 1), /Row 2/)
  assert.throws(() => prepareReviewCsv(parseReviewCsv(encode('a\n' + 'x'.repeat(5001))), 0), /5,000/)
  assert.throws(() => prepareReviewCsv({ headers: ['review'], rows: Array.from({ length: 1000 }, () => ['"'.repeat(2500)]) }, 0), /transformed/)
})
