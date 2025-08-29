import React from 'react'

export const Dashboard: React.FC = () => {
  const [stats, setStats] = React.useState<any>(null)
  const [logs, setLogs] = React.useState<any[]>([])
  const [violations, setViolations] = React.useState<any[]>([])
  const [clearingLogs, setClearingLogs] = React.useState(false)
  const [clearingViolations, setClearingViolations] = React.useState(false)

  const refresh = React.useCallback(()=>{
    fetch('/stats').then(r=>r.json()).then(setStats).catch(()=>{})
    fetch('/recognition/logs').then(r=>r.json()).then(d=>setLogs(d.logs||[])).catch(()=>{})
    fetch('/admin/violations').then(r=>r.json()).then(d=>setViolations(d.items||[])).catch(()=>{})
  },[])

  React.useEffect(()=>{ refresh(); const ws=new WebSocket((location.protocol==='https:'?'wss':'ws')+`://${location.host}/ws/notifications`); ws.onmessage=e=>{try{const m=JSON.parse(e.data); if(m?.type==='violation'){fetch('/admin/violations').then(r=>r.json()).then(d=>setViolations(d.items||[]))}}catch{}}; return ()=>{try{ws.close()}catch{}} },[refresh])

  return (
    <div style={{display:'flex',flexDirection:'column',gap:'1.4rem'}}>
      <div className="metrics">
        <div className="metric-card">
          <div className="metric-icon">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor"><path d="M4 4h16v4H4zM4 10h10v4H4zM4 16h16v4H4z"/></svg>
          </div>
            <div className="metric-body">
              <div className="metric-value">{stats?.total_students ?? '-'}</div>
              <div className="metric-label">Students</div>
            </div>
        </div>
        <div className="metric-card">
          <div className="metric-icon ok">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor"><path d="M3 12l7 7 11-14"/></svg>
          </div>
            <div className="metric-body">
              <div className="metric-value">{stats?.total_access_attempts ?? '-'}</div>
              <div className="metric-label">Access Attempts</div>
            </div>
        </div>
        <div className="metric-card">
          <div className="metric-icon warn">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor"><path d="M12 9v4"/><circle cx="12" cy="17" r="1"/><path d="M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"/></svg>
          </div>
            <div className="metric-body">
              <div className="metric-value">{(stats?.recognition_rate ?? 0)+'%'}</div>
              <div className="metric-label">Recognition Rate</div>
            </div>
        </div>
        <div className="metric-card">
          <div className="metric-icon err">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor"><path d="M17 2H7a2 2 0 0 0-2 2v16l7-3 7 3V4a2 2 0 0 0-2-2z"/></svg>
          </div>
            <div className="metric-body">
              <div className="metric-value">{violations.length}</div>
              <div className="metric-label">Violations</div>
            </div>
        </div>
      </div>

  <div style={{display:'grid',gridTemplateColumns:'1.4fr 1fr 1fr',gap:'1rem'}}>
        <div className="chart-box" style={{minHeight:260}}>
          <h4 className="chart-title" style={{display:'flex',justifyContent:'space-between',alignItems:'center'}}>Recent Access Logs <button className="btn secondary" disabled={clearingLogs} onClick={async()=>{ if(!confirm('Clear all access logs?')) return; setClearingLogs(true); try{ await fetch('/recognition/logs',{method:'DELETE'}); refresh() } finally { setClearingLogs(false)} }}>Clear</button></h4>
          <div style={{overflow:'auto'}}> 
            <table className="table" style={{fontSize:'.65rem'}}>
              <thead><tr><th>Time</th><th>Status</th><th>Name</th><th>Roll</th><th>Conf</th></tr></thead>
              <tbody>
                {logs.slice(0,15).map(l => (
                  <tr key={l.id}>
                    <td>{l.timestamp||''}</td>
                    <td>{l.status}</td>
                    <td>{l.student_name||'-'}</td>
                    <td>{l.roll_no||'-'}</td>
                    <td>{typeof l.confidence==='number'? l.confidence.toFixed(2):'-'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
        <div className="chart-box" style={{minHeight:260}}>
          <h4 className="chart-title" style={{display:'flex',justifyContent:'space-between',alignItems:'center'}}>Recent Violations <button className="btn secondary" disabled={clearingViolations} onClick={async()=>{ if(!confirm('Clear all violations?')) return; setClearingViolations(true); try{ await fetch('/admin/violations',{method:'DELETE'}); refresh() } finally { setClearingViolations(false)} }}>Clear</button></h4>
          <div style={{display:'flex',flexDirection:'column',gap:8,overflow:'auto'}}>
            {violations.slice(0,5).map(v=> (
              <div key={v.id} style={{display:'flex',flexDirection:'column',gap:4,border:'1px solid var(--border)',padding:6,borderRadius:8}}>
                <div style={{display:'flex',justifyContent:'space-between',fontSize:'.6rem'}}>
                  <span>Score {v.score?.toFixed?.(2) ?? v.score}</span>
                  <span style={{opacity:.7}}>{v.created_at}</span>
                </div>
                {v.video_url && <video style={{width:'100%',borderRadius:4}} src={v.video_url} controls />}
              </div>
            ))}
          </div>
        </div>
        <div className="chart-box" style={{minHeight:260,display:'flex',flexDirection:'column',justifyContent:'space-between'}}>
          <h4 className="chart-title" style={{display:'flex',justifyContent:'space-between',alignItems:'center'}}>Summary</h4>
          <div style={{display:'flex',flexDirection:'column',gap:6}}>
            <div style={{fontSize:'2.2rem',fontWeight:600,color:'var(--text)'}}>{stats?.total_access_attempts ?? '-'}</div>
            <div style={{fontSize:'.6rem',letterSpacing:.5,color:'var(--text-faint)',textTransform:'uppercase'}}>Total Access Attempts</div>
            <div style={{fontSize:'.75rem',color:'var(--text-dim)'}}>Recognition Rate: <strong>{(stats?.recognition_rate??0)+'%'}</strong></div>
          </div>
          <div style={{fontSize:'.58rem',color:'var(--text-faint)'}}>Last update: {new Date().toLocaleTimeString()}</div>
        </div>
      </div>
    </div>
  )
}
