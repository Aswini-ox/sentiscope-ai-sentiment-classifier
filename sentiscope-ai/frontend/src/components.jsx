import { AlertCircle, ArrowRight, CheckCircle2, FileText, LoaderCircle, RefreshCw, Search, X } from 'lucide-react'
import { Link } from 'react-router-dom'
import { dateTime, score } from './api'

export function PageHeading({ eyebrow, title, description, action }) {
  return <div className="page-heading"><div><div className="eyebrow"><span className="eyebrow-dot" />{eyebrow}</div><h1>{title}</h1><p>{description}</p></div>{action && <div className="heading-action">{action}</div>}</div>
}
export function Button({ children, variant = 'primary', className = '', ...props }) {
  return <button className={`button button-${variant} ${className}`} {...props}>{children}</button>
}
export function Panel({ children, className = '' }) { return <section className={`panel ${className}`}>{children}</section> }
export function PanelTitle({ title, subtitle, action }) { return <div className="panel-heading"><div><h2>{title}</h2>{subtitle && <p>{subtitle}</p>}</div>{action}</div> }
export function Status({ sentiment }) { return <span className={`sentiment ${sentiment || ''}`}><span />{sentiment || 'Unknown'}</span> }
export function ErrorBox({ message, onRetry }) { return <div className="alert alert-error" role="alert"><AlertCircle size={18}/><span>{message}</span>{onRetry && <button onClick={onRetry}>Try again</button>}</div> }
export function SuccessBox({ children }) { return <div className="alert alert-success" role="status"><CheckCircle2 size={18}/><span>{children}</span></div> }
export function Loading({ label = 'Loading your data' }) { return <div className="state"><LoaderCircle className="spin" size={25}/><p>{label}...</p></div> }
export function Empty({ title, description, action, icon: Icon = FileText }) { return <div className="state empty"><div className="state-icon"><Icon size={23}/></div><h3>{title}</h3><p>{description}</p>{action}</div> }
export function TextLink({ to, children }) { return <Link className="text-link" to={to}>{children}<ArrowRight size={15}/></Link> }
export function RecordsTable({ items, onDelete, onView, compact = false, showModelVersion = false }) {
  return <div className="table-wrap"><table className={compact ? 'compact-table' : ''}><thead><tr><th>TEXT</th><th>SENTIMENT</th><th>MODEL SCORE</th><th>SOURCE</th>{showModelVersion && <th>MODEL VERSION</th>}<th>DATE</th>{onDelete && <th><span className="sr-only">Actions</span></th>}</tr></thead><tbody>{items.map(item => <tr key={item.id}><td>{onView ? <button type="button" className="record-text record-button" title="View full analysis" onClick={() => onView(item)}>{item.text}</button> : <div className="record-text" title={item.text}>{item.text}</div>}<div className="record-id">#{item.id}</div></td><td><Status sentiment={item.sentiment}/></td><td className="muted-cell">{score(item.decision_score)}</td><td><span className="source-label">{item.source === 'batch' ? 'Bulk' : 'Single'}</span></td>{showModelVersion && <td className="muted-cell model-version">{typeof item.model_version === 'string' && item.model_version.trim() ? item.model_version : 'Not recorded'}</td>}<td className="muted-cell date-cell">{dateTime(item.created_at)}</td>{onDelete && <td><button className="icon-button delete-button" title="Delete record" aria-label={`Delete record ${item.id}`} onClick={() => onDelete(item)}><X size={16}/></button></td>}</tr>)}</tbody></table></div>
}
export function Filters({ filters, setFilters, search = true }) {
  const set = (key, value) => setFilters(prev => ({ ...prev, [key]: value }))
  return <div className="filters">{search && <label className="filter-search"><Search size={16}/><input aria-label="Search text" placeholder="Search text..." maxLength={200} value={filters.search || ''} onChange={e => set('search', e.target.value)}/></label>}<select aria-label="Filter by sentiment" value={filters.sentiment || ''} onChange={e => set('sentiment', e.target.value)}><option value="">All sentiments</option><option value="positive">Positive</option><option value="neutral">Neutral</option><option value="negative">Negative</option></select><select aria-label="Filter by source" value={filters.source || ''} onChange={e => set('source', e.target.value)}><option value="">All sources</option><option value="single">Single</option><option value="batch">Bulk</option></select><label className="date-filter"><span>From</span><input type="date" aria-label="From date (UTC)" value={filters.date_from || ''} onChange={e => set('date_from', e.target.value)}/></label><label className="date-filter"><span>To</span><input type="date" aria-label="To date (UTC)" value={filters.date_to || ''} onChange={e => set('date_to', e.target.value)}/></label><button className="clear-filters" onClick={() => setFilters({})}><RefreshCw size={14}/> Reset</button></div>
}
export function validFilters(filters) { return !filters.date_from || !filters.date_to || filters.date_from <= filters.date_to }
export function cleanFilters(filters) { return Object.fromEntries(Object.entries(filters).filter(([, value]) => value !== '')) }
