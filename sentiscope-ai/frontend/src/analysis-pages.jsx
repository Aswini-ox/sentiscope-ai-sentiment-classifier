import { useMemo, useRef, useState } from 'react'
import { Link, useOutletContext } from 'react-router-dom'
import { ArrowRight, ClipboardList, FileDown, FileText, Lightbulb, LoaderCircle, Sparkles, UploadCloud, X } from 'lucide-react'
import { api, dateTime, errorMessage, score } from './api'
import { Button, Empty, ErrorBox, PageHeading, Panel, PanelTitle, RecordsTable, Status, SuccessBox } from './components'
import { batchSummary, classifiedCsv, downloadCsv, summaryCsv } from './batch-export'
import { MAX_CSV_BYTES, parseReviewCsv, prepareReviewCsv } from './csv-import'

function isRecord(data) { return data && typeof data.id === 'number' && typeof data.text === 'string' && ['positive', 'negative', 'neutral'].includes(data.sentiment) && typeof data.decision_score === 'number' && Array.isArray(data.important_words) }

export function Analyzer() {
  const { refresh } = useOutletContext()
  const [text, setText] = useState('')
  const [result, setResult] = useState(null)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const analyze = async event => {
    event.preventDefault()
    if (!text.trim()) { setError('Enter some text to analyze.'); return }
    if (Array.from(text.trim()).length > 5000 || text.includes('\0') || (text.isWellFormed && !text.isWellFormed())) { setError('Text must be 5,000 characters or fewer, with valid Unicode and no null characters.'); return }
    setBusy(true); setError(''); setResult(null)
    try { const response = await api.post('/analyze', { text: text.trim() }); if (!isRecord(response.data)) throw new Error('Unexpected backend response.'); setResult(response.data); refresh() } catch (err) { setError(errorMessage(err)) } finally { setBusy(false) }
  }
  return <><PageHeading eyebrow="UNDERSTAND THE DETAILS" title="Sentiment Analyzer" description="Explore the sentiment behind English product reviews and customer feedback."/><div className="analyzer-grid"><div><Panel className="input-panel"><PanelTitle title="Your text" subtitle="Paste or type the text you'd like to analyze." action={<span className="panel-tag">SINGLE ANALYSIS</span>}/><form onSubmit={analyze}><label className="field-label" htmlFor="analysis-text">Text to analyze</label><textarea id="analysis-text" placeholder="Type or paste an English product review here..." value={text} onChange={e => { setText(e.target.value); if (error) setError('') }}/><div className="textarea-meta"><span>Supported: up to 5,000 characters</span><span>{Array.from(text).length.toLocaleString()} / 5,000</span></div><div className="example-reviews"><span>TRY AN EXAMPLE</span><div>{["The fabric feels soft and the fit is perfect.", "The item arrived damaged and the quality was disappointing.", "The style is nice, but the size runs a little small."].map(example => <button type="button" key={example} disabled={busy} onClick={() => { setText(example); setResult(null); setError('') }}>{example}</button>)}</div></div>{error && <ErrorBox message={error}/>}<div className="form-actions"><button type="button" className="clear-button" onClick={() => { setText(''); setResult(null); setError('') }} disabled={busy || (!text && !result)}>Clear text</button><Button type="submit" disabled={busy || !text.trim()}>{busy ? <LoaderCircle className="spin" size={17}/> : <Sparkles size={17}/>} {busy ? 'Analyzing...' : 'Analyze sentiment'} <ArrowRight size={16}/></Button></div></form></Panel><div className="tip-box"><Lightbulb size={19}/><div><strong>A little context goes a long way</strong><p>Use a complete English product review for a more meaningful result.</p></div></div></div><Panel className="result-panel"><PanelTitle title="Analysis result" subtitle="Your insight, at a glance"/>{busy ? <LoadingResult/> : result ? <div className="result-content"><div className={`result-emblem ${result.sentiment}`}><Sparkles size={27}/></div><div className="result-label">DETECTED SENTIMENT</div><Status sentiment={result.sentiment}/><p className="result-description">The model classified this text as <strong>{result.sentiment}</strong>.</p><div className="result-metrics"><div><span>Model score</span><strong>{score(result.decision_score)}</strong></div><div><span>Analyzed</span><strong>{dateTime(result.created_at)}</strong></div></div><p className="score-note">The decision score is a model score, not a confidence percentage.</p><div className="keywords"><span>IMPORTANT WORDS</span><div>{result.important_words?.length ? result.important_words.map((word, index) => <span className="keyword" key={`${word}-${index}`}>{word}</span>) : <p>No important words returned.</p>}</div></div><Link className="text-link" to="/history">View in history <ArrowRight size={15}/></Link></div> : <Empty icon={Sparkles} title="Your insights await" description="Enter your text and run an analysis to see the sentiment and important words."/>}</Panel></div><div className="bottom-prompt"><div><div className="prompt-icon"><UploadCloud size={19}/></div><div><strong>Have more to analyze?</strong><p>Process a whole collection of texts at once.</p></div></div><Link to="/bulk" className="text-link">Try bulk analysis <ArrowRight size={15}/></Link></div></>
}
function LoadingResult() { return <div className="state"><LoaderCircle className="spin" size={25}/><p>Finding the sentiment...</p></div> }
export function BulkAnalysis() {
  const { refresh } = useOutletContext()
  const inputRef = useRef(null)
  const [file, setFile] = useState(null)
  const [column, setColumn] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [checking, setChecking] = useState(false)
  const [result, setResult] = useState(null)
  const prepared = useMemo(() => {
    if (!file || column === '') return null
    try { return prepareReviewCsv(file, Number(column)) } catch (err) { return { error: err.message || 'Could not prepare the CSV.' } }
  }, [file, column])
  const chooseFile = async selected => {
    if (busy || checking) return
    setFile(null); setColumn(''); setResult(null); setError('')
    if (!selected) return
    if (!selected.name.toLowerCase().endsWith('.csv')) { setError('Choose a CSV file.'); return }
    if (selected.size > MAX_CSV_BYTES) { setError('The original CSV must be 2 MiB or smaller.'); return }
    setChecking(true)
    try {
      const parsed = parseReviewCsv(await selected.arrayBuffer())
      setFile({ raw: selected, ...parsed })
      const textColumn = parsed.headers.indexOf('text')
      if (textColumn >= 0) setColumn(String(textColumn))
    } catch (err) { setError(err.message || 'Could not read this file.') } finally { setChecking(false) }
  }
  const run = async () => {
    if (!file || !prepared || prepared.error || busy) return
    const transformed = new Blob([prepared.content], { type: 'text/csv;charset=utf-8' })
    if (file.raw.size > MAX_CSV_BYTES || transformed.size > MAX_CSV_BYTES) { setError('Both the original and transformed CSV must be 2 MiB or smaller.'); return }
    setBusy(true); setError(''); setResult(null)
    const form = new FormData(); form.append('file', transformed, 'selected-text.csv')
    try { const response = await api.post('/analyze/batch', form); if (!Array.isArray(response.data?.items) || response.data.count !== file.rows.length || response.data.count !== response.data.items.length || !response.data.items.every(isRecord)) throw new Error('Unexpected backend response.'); setResult(response.data); refresh() } catch (err) { setError(errorMessage(err)) } finally { setBusy(false) }
  }
  const template = () => downloadCsv('text\n', 'sentiscope-template.csv')
  return <><PageHeading eyebrow="ANALYZE AT SCALE" title="Bulk Analysis" description="Turn a collection of feedback into insights in one go."/><div className="bulk-grid"><Panel className="upload-panel"><PanelTitle title="Upload your CSV" subtitle="Preview your file and choose the column containing review text."/><div className="dropzone" onDragOver={e => e.preventDefault()} onDrop={e => { e.preventDefault(); if (!busy && !checking) chooseFile(e.dataTransfer.files[0]) }}><div className="upload-icon"><UploadCloud size={25}/></div><h3>Drop your file here</h3><p>or choose a CSV file from your device</p><input ref={inputRef} type="file" accept=".csv,text/csv" hidden onChange={e => { chooseFile(e.target.files[0]); e.target.value = '' }}/><Button variant="secondary" disabled={busy || checking} onClick={() => inputRef.current?.click()}>{checking ? 'Checking file...' : 'Browse files'}</Button><span className="upload-limits">UTF-8 CSV · Up to 2 MiB · Max 1,000 rows</span></div>{file && <><div className="selected-file"><div className="file-icon"><FileText size={19}/></div><div><strong>{file.raw.name}</strong><span>{file.rows.length.toLocaleString()} {file.rows.length === 1 ? 'row' : 'rows'} · {(file.raw.size / 1024).toFixed(1)} KB</span></div><button className="icon-button" aria-label="Remove selected file" disabled={busy} onClick={() => { setFile(null); setColumn(''); setResult(null); setError('') }}><X size={18}/></button></div><label htmlFor="csv-column" className="field-label">Choose the column containing text</label><select id="csv-column" className="csv-column-select" value={column} disabled={busy} onChange={e => { setColumn(e.target.value); setResult(null); setError('') }}><option value="">Select a column</option>{file.headers.map((header, index) => <option key={index} value={String(index)}>{header || `(Unnamed column ${index + 1})`}</option>)}</select><p className="csv-helper">Only the selected column is sent to the backend as <code>text</code>. Other columns remain in your browser.</p><CsvPreview file={file}/></>}{error && <ErrorBox message={error}/>} {prepared?.error && <ErrorBox message={prepared.error}/>}<div className="bulk-action"><Button disabled={!file || !prepared || !!prepared.error || busy || checking} onClick={run}>{busy ? <LoaderCircle className="spin" size={17}/> : <Sparkles size={17}/>} {busy ? 'Analyzing file...' : 'Analyze file'} <ArrowRight size={16}/></Button></div></Panel><div><Panel className="guide-panel"><div className="guide-icon"><ClipboardList size={21}/></div><h2>Before you upload</h2><p>For a smooth analysis, make sure your file follows these guidelines.</p><div className="guide-step"><span>01</span><div><strong>Use a CSV file</strong><p>Save as UTF-8 CSV. Both original and prepared files must be at most 2 MiB.</p></div></div><div className="guide-step"><span>02</span><div><strong>Select your text column</strong><p>Headers must be unique, but can have any name. Preview and choose the review column.</p></div></div><div className="guide-step"><span>03</span><div><strong>One text per row</strong><p>Up to 1,000 rows; selected texts must be 1–5,000 characters. Blank or invalid rows reject the file.</p></div></div><button className="text-link template-link" onClick={template}><FileDown size={16}/> Download CSV template</button></Panel></div></div>{result && <BatchResults result={result}/>}</>
}
function CsvPreview({ file }) {
  const shown = file.headers.slice(0, 12)
  const preview = value => value.length > 120 ? `${value.slice(0, 120)}…` : value
  return <div className="csv-preview"><div className="csv-preview-heading"><strong>File preview</strong><span>First {Math.min(5, file.rows.length)} rows{file.headers.length > shown.length ? ' · first 12 columns' : ''}; long cells are truncated.</span></div><div className="table-wrap"><table><thead><tr><th>ROW</th>{shown.map((header, index) => <th key={index}>{preview(header || `(Unnamed column ${index + 1})`)}</th>)}</tr></thead><tbody>{file.rows.slice(0, 5).map((row, index) => <tr key={index}><td>{index + 1}</td>{row.slice(0, shown.length).map((cell, cellIndex) => <td key={cellIndex}><div className="preview-cell">{preview(cell)}</div></td>)}</tr>)}</tbody></table></div></div>
}

function BatchResults({ result }) {
  const counts = batchSummary(result.items)
  const total = result.items.length
  return <Panel className="bulk-results"><PanelTitle title="Analysis complete" subtitle={`${result.count.toLocaleString()} ${result.count === 1 ? 'text was' : 'texts were'} analyzed and saved.`}/><SuccessBox>Your results are saved to history.</SuccessBox><div className="batch-summary-head"><div><h3>Batch summary</h3><p>Counts and percentages for this upload only.</p></div><span className="panel-tag">{total.toLocaleString()} CLASSIFIED</span></div><div className="batch-summary-grid">{['positive', 'neutral', 'negative'].map(sentiment => <div className={`batch-summary-card ${sentiment}`} key={sentiment}><Status sentiment={sentiment}/><strong>{counts[sentiment].toLocaleString()}</strong><span>{total ? (counts[sentiment] / total * 100).toFixed(1) : '0.0'}% of this batch</span></div>)}</div><div className="batch-downloads"><Button variant="secondary" onClick={() => downloadCsv(classifiedCsv(result.items), 'sentiscope-batch-results.csv')}><FileDown size={16}/> Download classified CSV</Button><Button variant="secondary" onClick={() => downloadCsv(summaryCsv(result.items), 'sentiscope-batch-summary.csv')}><FileDown size={16}/> Download summary CSV</Button></div><p className="batch-export-note">Downloads contain only this batch response. Save them before leaving this page; the API does not identify past batches separately.</p><RecordsTable items={result.items} showModelVersion/></Panel>
}
