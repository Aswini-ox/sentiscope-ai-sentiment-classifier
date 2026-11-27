import { useEffect, useState } from 'react'
import { Link, useOutletContext } from 'react-router-dom'
import { Activity, ArrowDownRight, ArrowUpRight, BarChart3, CircleDot, MessageSquareText, Sparkles, TrendingUp } from 'lucide-react'
import { Area, AreaChart, Bar, BarChart, CartesianGrid, Cell, Pie, PieChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { api, errorMessage, percent, shortDate } from './api'
import { Empty, ErrorBox, Filters, Loading, PageHeading, Panel, PanelTitle, RecordsTable, TextLink, cleanFilters, validFilters } from './components'
import { groupDaily } from './insights'

const colors = { positive: '#3bb894', neutral: '#8e82ed', negative: '#f1898d' }
export function useApi(path, params, revision = 0, enabled = true) {
  const [state, setState] = useState({ loading: true, data: null, error: '', requestKey: null })
  const key = JSON.stringify(params || {})
  const requestKey = `${path}:${key}:${revision}`
  useEffect(() => {
    if (!enabled) return
    let active = true
    setState({ loading: true, data: null, error: '', requestKey })
    api.get(path, { params: JSON.parse(key) }).then(response => { const data = response.data; if (!data || typeof data !== 'object' || (path === '/analytics' && (!data.sentiments || !Array.isArray(data.daily) || !Array.isArray(data.top_words) || typeof data.total !== 'number')) || (path === '/history' && (!Array.isArray(data.items) || typeof data.total !== 'number'))) throw new Error('Unexpected backend response.'); if (active) setState({ loading: false, data, error: '', requestKey }) }).catch(error => { if (active) setState({ loading: false, data: null, error: errorMessage(error), requestKey }) })
    return () => { active = false }
  }, [path, key, enabled, requestKey])
  return !enabled || state.requestKey === requestKey ? state : { loading: true, data: null, error: '' }
}
function StatCard({ icon: Icon, label, value, detail, tone }) {
  return <Panel className="stat-card"><div className="stat-top"><span>{label}</span><div className={`stat-icon ${tone}`}><Icon size={19}/></div></div><div className="stat-value">{value}</div><div className="stat-detail">{detail}</div></Panel>
}
export function StatGrid({ data }) {
  const total = data.total || 0
  return <div className="stat-grid"><StatCard icon={MessageSquareText} label="Total analyses" value={total.toLocaleString()} detail="Texts analyzed in this view" tone="violet"/><StatCard icon={ArrowUpRight} label="Positive" value={percent(data.sentiments.positive, total)} detail={`${data.sentiments.positive.toLocaleString()} positive responses`} tone="green"/><StatCard icon={CircleDot} label="Neutral" value={percent(data.sentiments.neutral, total)} detail={`${data.sentiments.neutral.toLocaleString()} neutral responses`} tone="blue"/><StatCard icon={ArrowDownRight} label="Negative" value={percent(data.sentiments.negative, total)} detail={`${data.sentiments.negative.toLocaleString()} negative responses`} tone="rose"/></div>
}
export function TrendChart({ data }) {
  const [period, setPeriod] = useState('daily')
  const grouped = groupDaily(data || [], period)
  const label = value => period === 'monthly' ? new Date(`${value}T00:00:00Z`).toLocaleDateString(undefined, { month: 'short', year: '2-digit', timeZone: 'UTC' }) : shortDate(value)
  return <><div className="trend-controls"><div className="period-toggle" role="group" aria-label="Trend interval">{['daily', 'weekly', 'monthly'].map(value => <button type="button" key={value} className={period === value ? 'selected' : ''} aria-pressed={period === value} onClick={() => setPeriod(value)}>{value}</button>)}</div><span>UTC · weeks start Monday</span></div>{!grouped.length ? <Empty title="Your trends start here" description="Analyze some text to see how sentiment changes over time." icon={TrendingUp}/> : <div className="chart-wrap"><ResponsiveContainer width="100%" height="100%"><AreaChart data={grouped} margin={{ top: 14, right: 10, left: -22, bottom: 0 }}><defs><linearGradient id="positiveFill" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stopColor="#5dceab" stopOpacity={0.2}/><stop offset="100%" stopColor="#5dceab" stopOpacity={0}/></linearGradient></defs><CartesianGrid vertical={false} stroke="#edf0f7"/><XAxis dataKey="date" tickFormatter={label} axisLine={false} tickLine={false} tick={{ fill: '#9ca5b8', fontSize: 11 }} minTickGap={18}/><YAxis allowDecimals={false} axisLine={false} tickLine={false} tick={{ fill: '#9ca5b8', fontSize: 11 }}/><Tooltip labelFormatter={value => `${period === 'weekly' ? 'Week of ' : period === 'monthly' ? 'Month of ' : ''}${value} · UTC`} contentStyle={{ border: '1px solid #e7eaf3', borderRadius: 10, boxShadow: '0 8px 24px #202c4d12' }}/>{Object.entries(colors).map(([name, color]) => <Area key={name} type="monotone" dataKey={name} stroke={color} fill={name === 'positive' ? 'url(#positiveFill)' : 'transparent'} strokeWidth={2.5} dot={grouped.length <= 14 ? { r: 3 } : false}/>)}</AreaChart></ResponsiveContainer></div>}<p className="chart-note">Totals include matching records only; empty periods are not shown.</p></>
}
export function Distribution({ data }) {
  const entries = ['positive', 'neutral', 'negative'].map(name => ({ name, value: data.sentiments[name] || 0 }))
  return <div className="distribution"><div className="donut"><ResponsiveContainer width="100%" height="100%"><PieChart><Pie data={data.total ? entries : [{ name: 'empty', value: 1 }]} innerRadius="72%" outerRadius="95%" dataKey="value" stroke="none" paddingAngle={data.total ? 3 : 0}>{(data.total ? entries : [{ name: 'empty' }]).map(entry => <Cell key={entry.name} fill={colors[entry.name] || '#eef0f8'}/>)}</Pie></PieChart></ResponsiveContainer><div className="donut-center"><strong>{data.total.toLocaleString()}</strong><span>total</span></div></div><div className="legend">{entries.map(entry => <div key={entry.name}><span><i style={{ background: colors[entry.name] }}/>{entry.name}</span><strong>{percent(entry.value, data.total)}</strong></div>)}</div></div>
}
export function ChartLegend() { return <div className="chart-legend">{Object.entries(colors).map(([name, color]) => <span key={name}><i style={{ background: color }}/>{name}</span>)}</div> }
function SentimentBarChart({ data }) {
  const entries = ['positive', 'negative', 'neutral'].map(sentiment => ({ sentiment, count: data.sentiments[sentiment] }))
  return <Panel className="category-panel"><PanelTitle title="Sentiment comparison" subtitle="Number of matching analyses by sentiment"/><div className="sentiment-bar-values">{entries.map(item => <span key={item.sentiment}><i style={{ background: colors[item.sentiment] }}/><span>{item.sentiment}</span><strong>{item.count.toLocaleString()}</strong></span>)}</div>{data.total === 0 ? <Empty title="No analyses to compare" description="Sentiment counts will appear once matching analyses are available." icon={BarChart3}/> : <div className="category-chart"><ResponsiveContainer width="100%" height="100%"><BarChart layout="vertical" data={entries} margin={{ top: 4, right: 20, bottom: 0, left: 0 }}><CartesianGrid horizontal={false} stroke="#edf0f7"/><XAxis type="number" allowDecimals={false} axisLine={false} tickLine={false} tick={{ fill: '#9ca5b8', fontSize: 11 }}/><YAxis type="category" dataKey="sentiment" width={85} axisLine={false} tickLine={false} tick={{ fill: '#7e899e', fontSize: 11 }}/><Tooltip contentStyle={{ border: '1px solid #e7eaf3', borderRadius: 10 }}/><Bar dataKey="count" name="Analyses" radius={[0, 5, 5, 0]} maxBarSize={25}>{entries.map(item => <Cell key={item.sentiment} fill={colors[item.sentiment]}/>)}</Bar></BarChart></ResponsiveContainer></div>}</Panel>
}
function WordPanel({ sentiment, filters, revision, refresh }) {
  const selected = !filters.sentiment || filters.sentiment === sentiment
  const result = useApi('/analytics', { ...cleanFilters(filters), sentiment }, revision, selected && validFilters(filters))
  return <Panel className="word-insight-panel"><PanelTitle title={`${sentiment === 'positive' ? 'Positive' : 'Negative'} word insights`} subtitle={`Important words in ${sentiment} analyses, not word-level sentiment.`}/>{!selected ? <Empty title="Excluded by sentiment filter" description={`Select all sentiments or ${sentiment} to see these words.`} icon={BarChart3}/> : result.loading ? <Loading label={`Loading ${sentiment} words`}/> : result.error ? <ErrorBox message={result.error} onRetry={refresh}/> : result.data.top_words.length ? <div className="word-list single">{result.data.top_words.map((word, index) => <div className="word-item" key={word.word}><span className="word-rank">{String(index + 1).padStart(2, '0')}</span><strong title={word.word}>{word.word}</strong><div className={`word-bar ${sentiment}`}><span style={{ width: `${word.count / result.data.top_words[0].count * 100}%` }}/></div><span>{word.count}</span></div>)}</div> : <Empty title={`No ${sentiment} words yet`} description={`No important words were returned for matching ${sentiment} analyses.`} icon={BarChart3}/>}</Panel>
}
export function Overview() {
  const { revision, refresh } = useOutletContext()
  const analytics = useApi('/analytics', {}, revision)
  const history = useApi('/history', { page_size: 5 }, revision)
  return <><PageHeading eyebrow="YOUR WORKSPACE" title="Good to see you!" description="Here's what's happening with your customer feedback." action={<Link className="button button-primary" to="/analyzer"><Sparkles size={17}/> Analyze text</Link>}/>
    <div className="welcome-banner"><div className="welcome-content"><span className="banner-kicker"><span>✦</span> SENTIMENT INTELLIGENCE</span><h2>Understand the sentiment<br/>behind every word.</h2><p>Turn feedback into meaningful insights and make decisions with confidence.</p><Link to="/analyzer" className="banner-link">Start an analysis <span>→</span></Link></div><div className="banner-art" aria-hidden="true"><div className="orbit orbit-one"/><div className="orbit orbit-two"/><div className="art-card art-card-one"><span className="art-line short"/><span className="art-line"/><span className="art-line medium"/><span className="art-pill">✦</span></div><div className="art-card art-card-two"><Activity size={30}/><span className="art-line"/><span className="art-line short"/></div><div className="art-spark spark-one">✦</div><div className="art-spark spark-two">✧</div></div></div>
    {analytics.loading ? <Loading/> : analytics.error ? <ErrorBox message={analytics.error} onRetry={refresh}/> : <><div className="section-heading"><div><h2>At a glance</h2><p>Your sentiment snapshot, based on all analyses.</p></div><TextLink to="/analytics">View analytics</TextLink></div><StatGrid data={analytics.data}/><div className="dashboard-grid"><Panel className="trend-panel"><PanelTitle title="Sentiment over time" subtitle="Sentiment counts over time"/><TrendChart data={analytics.data.daily}/><ChartLegend/></Panel><Panel><PanelTitle title="Sentiment breakdown" subtitle="Distribution of all analyses"/><Distribution data={analytics.data}/></Panel></div><SentimentBarChart data={analytics.data}/></>}
    <Panel className="recent-panel"><PanelTitle title="Recent activity" subtitle="Your latest sentiment analyses" action={<TextLink to="/history">View all</TextLink>}/>{history.loading ? <Loading/> : history.error ? <ErrorBox message={history.error} onRetry={refresh}/> : history.data.items.length ? <RecordsTable items={history.data.items}/> : <Empty title="No analyses yet" description="Your recent activity will appear here once you analyze text." action={<Link to="/analyzer" className="button button-secondary">Get started <span>→</span></Link>}/>}</Panel>
  </>
}
export function Analytics() {
  const { revision, refresh } = useOutletContext()
  const [filters, setFilters] = useState({})
  const valid = validFilters(filters)
  const analytics = useApi('/analytics', cleanFilters(filters), revision, valid)
  return <><PageHeading eyebrow="EXPLORE YOUR DATA" title="Analytics" description="Discover patterns and understand the bigger picture."/><Panel className="filter-panel"><PanelTitle title="Refine your view" subtitle="Filters apply to all insights below. Dates are in UTC."/><Filters filters={filters} setFilters={setFilters}/></Panel>{!valid ? <ErrorBox message="The start date must be on or before the end date."/> : analytics.loading ? <Loading/> : analytics.error ? <ErrorBox message={analytics.error} onRetry={refresh}/> : <><div className="section-heading"><div><h2>Sentiment snapshot</h2><p>Based on the analyses matching your filters.</p></div></div><StatGrid data={analytics.data}/><div className="dashboard-grid"><Panel><PanelTitle title="Sentiment over time" subtitle="Sentiment counts over time"/><TrendChart data={analytics.data.daily}/><ChartLegend/></Panel><Panel><PanelTitle title="Sentiment breakdown" subtitle="Distribution across this view"/><Distribution data={analytics.data}/></Panel></div><SentimentBarChart data={analytics.data}/><div className="word-insights-grid"><WordPanel sentiment="positive" filters={filters} revision={revision} refresh={refresh}/><WordPanel sentiment="negative" filters={filters} revision={revision} refresh={refresh}/></div></>}</>
}
