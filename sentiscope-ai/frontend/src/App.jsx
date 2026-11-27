import { useCallback, useEffect, useState } from 'react'
import { NavLink, Outlet, Route, Routes, useLocation } from 'react-router-dom'
import { Activity, BarChart3, ChevronLeft, ChevronRight, CircleHelp, FileBarChart2, History, LayoutDashboard, Menu, MessageSquareText, PanelLeftClose, PanelLeftOpen, Plus, Settings, Sparkles, UploadCloud, X } from 'lucide-react'
import { api } from './api'
import { Overview, Analytics, HistoryPage, Reports, SettingsPage } from './pages'
import { Analyzer, BulkAnalysis } from './analysis-pages'

const navigation = [
  { path: '/', label: 'Overview', icon: LayoutDashboard },
  { path: '/analyzer', label: 'Sentiment Analyzer', icon: MessageSquareText },
  { path: '/bulk', label: 'Bulk Analysis', icon: UploadCloud },
  { path: '/analytics', label: 'Analytics', icon: BarChart3 },
  { path: '/history', label: 'History', icon: History },
  { path: '/reports', label: 'Reports', icon: FileBarChart2 },
  { path: '/settings', label: 'Settings', icon: Settings }
]
function Brand() { return <div className="brand"><div className="brand-mark"><Activity size={23} strokeWidth={2.6}/></div><div className="brand-copy"><strong>SentiScope <span>AI</span></strong><small>INTELLIGENCE, IN FOCUS</small></div></div> }
const offlineHealth = { status: 'offline', database: 'unavailable', model: 'unavailable' }
const isHealth = data => data && typeof data === 'object' && ['ok', 'unavailable'].includes(data.database) && ['ready', 'unavailable'].includes(data.model)
function Shell() {
  const [collapsed, setCollapsed] = useState(false)
  const [drawer, setDrawer] = useState(false)
  const [health, setHealth] = useState(null)
  const [revision, setRevision] = useState(0)
  const location = useLocation()
  const current = navigation.find(item => item.path === location.pathname)?.label || 'Overview'
  const refresh = useCallback(() => setRevision(value => value + 1), [])
  useEffect(() => { setDrawer(false) }, [location.pathname])
  useEffect(() => {
    let active = true
    api.get('/health').then(res => { if (active) setHealth(isHealth(res.data) ? res.data : offlineHealth) }).catch(error => { if (active) setHealth(isHealth(error.response?.data) ? error.response.data : offlineHealth) })
    return () => { active = false }
  }, [revision])
  return <div className={`app-shell ${collapsed ? 'sidebar-collapsed' : ''}`}>
    {drawer && <button className="drawer-backdrop" aria-label="Close navigation" onClick={() => setDrawer(false)}/>}
    <aside className={`sidebar ${drawer ? 'drawer-open' : ''}`}>
      <div className="brand-row"><Brand/><button className="mobile-close icon-button" aria-label="Close navigation" onClick={() => setDrawer(false)}><X size={20}/></button></div>
      <div className="nav-label">WORKSPACE</div>
      <nav className="nav-list" aria-label="Main navigation">{navigation.map(({ path, label, icon: Icon }) => <NavLink key={path} end={path === '/'} to={path} title={collapsed ? label : undefined} className={({ isActive }) => `nav-item ${isActive ? 'active' : ''}`}><Icon size={19}/><span>{label}</span></NavLink>)}</nav>
      <div className="sidebar-bottom"><div className="workspace-card"><div className="workspace-icon"><Sparkles size={18}/></div><div><strong>Made for clarity</strong><p>Turn every opinion into an opportunity.</p></div></div><div className="local-user"><div className="avatar">S</div><div><strong>Local workspace</strong><small>Single-user mode</small></div><CircleHelp size={16}/></div></div>
      <button className="collapse-button" title={collapsed ? 'Expand sidebar' : 'Collapse sidebar'} aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'} onClick={() => setCollapsed(!collapsed)}>{collapsed ? <ChevronRight size={15}/> : <ChevronLeft size={15}/>}</button>
    </aside>
    <div className="main-shell"><header className="topbar"><div className="topbar-left"><button className="mobile-menu icon-button" aria-label="Open navigation" onClick={() => setDrawer(true)}><Menu size={21}/></button><button className="desktop-collapse icon-button" title={collapsed ? 'Expand sidebar' : 'Collapse sidebar'} aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'} onClick={() => setCollapsed(!collapsed)}>{collapsed ? <PanelLeftOpen size={19}/> : <PanelLeftClose size={19}/>}</button><span className="breadcrumb-muted">Workspace</span><span className="breadcrumb-separator">/</span><strong>{current}</strong></div><div className="topbar-right"><span className={`connection ${health?.database === 'ok' && health?.model === 'ready' ? 'online' : ''}`}><i/>{!health ? 'Checking connection' : health.status === 'offline' ? 'Backend offline' : health.database !== 'ok' ? 'Database unavailable' : health.model === 'ready' ? 'Model ready' : 'Model unavailable'}</span><NavLink to="/analyzer" className="top-new"><Plus size={17}/><span>New analysis</span></NavLink><div className="top-avatar" title="Local workspace">S</div></div></header>
      <main className="content"><div className="scope-notice"><CircleHelp size={16}/><span><strong>Bundled model scope:</strong> trained predominantly on clothing reviews. Neutral recall is low; confirm source rights before deployment or redistribution.</span></div><Outlet context={{ refresh, revision, health }}/></main>
      <footer className="footer"><span>© {new Date().getFullYear()} SentiScope AI <span className="footer-separator">·</span> Your sentiment intelligence workspace</span><span>Built for better understanding <span className="footer-heart">✦</span></span></footer>
    </div>
  </div>
}
export default function App() { return <Routes><Route element={<Shell/>}><Route index element={<Overview/>}/><Route path="analyzer" element={<Analyzer/>}/><Route path="bulk" element={<BulkAnalysis/>}/><Route path="analytics" element={<Analytics/>}/><Route path="history" element={<HistoryPage/>}/><Route path="reports" element={<Reports/>}/><Route path="settings" element={<SettingsPage/>}/><Route path="*" element={<Overview/>}/></Route></Routes> }
