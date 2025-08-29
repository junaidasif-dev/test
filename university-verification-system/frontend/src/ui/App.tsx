import React, { useMemo, useState } from 'react'
import { Dashboard } from './pages/Dashboard'
import { EntryVerification } from './pages/EntryVerification'
import { ViolenceMonitor } from './pages/ViolenceMonitor'
import Admin from './pages/Admin.tsx'

const MoonIcon = () => (
  <svg className="moon" viewBox="0 0 24 24" fill="none" stroke="currentColor">
    <path d="M21 12.8A9 9 0 0 1 11.2 3a7 7 0 1 0 9.8 9.8Z" />
  </svg>
)
const SunIcon = () => (
  <svg className="sun" viewBox="0 0 24 24" fill="none" stroke="currentColor">
    <circle cx="12" cy="12" r="5" />
    <path d="M12 2v2M12 20v2M4.22 4.22l1.42 1.42M18.36 18.36l1.42 1.42M2 12h2M20 12h2M6.64 17.36l-1.42 1.42M19.78 4.22l-1.42 1.42" />
  </svg>
)

function useRoute() {
  const [route, setRoute] = useState(window.location.hash || '#/')
  React.useEffect(() => {
    const h = () => setRoute(window.location.hash || '#/')
    window.addEventListener('hashchange', h)
    return () => window.removeEventListener('hashchange', h)
  }, [])
  const push = (r: string) => { window.location.hash = r }
  return { route, push }
}

export default function App() {
  const { route, push } = useRoute()
  const active = useMemo(() => route.replace('#', ''), [route])
  const [theme, setTheme] = React.useState<string>(() => localStorage.getItem('uvs.theme') || 'dark')
  React.useEffect(()=>{
    document.documentElement.dataset.theme = theme
    localStorage.setItem('uvs.theme', theme)
  },[theme])
  const toggleTheme = () => setTheme(t => t==='dark' ? 'light':'dark')
  return (
    <div style={{height:'100%'}}>
      <header className="header">
        <div className="brand">
          <div className="logo-eye" aria-label="Campus Vision logo">
            <div className="eye">
              <div className="pupil" />
              <div className="eyelid" />
            </div>
          </div>
          <span>Campus Vision</span>
        </div>
        <div className="user-box">
          <button className="btn secondary accent-hover" aria-label="toggle theme" onClick={()=> setTheme(t=> t==='light'?'dark':'light')} style={{padding:'0.45rem 0.55rem'}}>{theme==='light'?'🌙':'☀️'}</button>
        </div>
      </header>
      <div className="layout">
        <aside className="sidebar">
          <nav className="nav">
            <a href="#/" className={active==='/'?'active':''}>
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor"><path d="M3 12l9-9 9 9"/><path d="M9 21V9h6v12"/></svg>
              <span>Dashboard</span>
            </a>
            <a href="#/entry" className={active==='/entry'?'active':''}>
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor"><rect x="3" y="4" width="18" height="16" rx="2"/><path d="M9 10h6M9 14h4"/></svg>
              <span>Entry</span>
            </a>
            <a href="#/violence" className={active==='/violence'?'active':''}>
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor"><path d="M12 2l4 7H8l4-7z"/><path d="M5 22l7-13 7 13H5z"/></svg>
              <span>Monitor</span>
            </a>
            <a href="#/admin" className={active==='/admin'?'active':''}>
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor"><circle cx="12" cy="8" r="4"/><path d="M6 20c0-3.3 2.7-6 6-6s6 2.7 6 6"/></svg>
              <span>Admin</span>
            </a>
          </nav>
        </aside>
        <main className="main">
          {active==='/' && <Dashboard />}
          {active==='/entry' && <EntryVerification />}
          {active==='/violence' && <ViolenceMonitor />}
          {active==='/admin' && <Admin />}
        </main>
      </div>
    </div>
  )
}
