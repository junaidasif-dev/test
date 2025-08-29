import React from 'react'

export const ViolenceMonitor: React.FC = () => {
  const [preferSub, setPreferSub] = React.useState(true)
  const [err, setErr] = React.useState('')
  const imgRef = React.useRef<HTMLImageElement>(null)

  React.useEffect(()=>{
    const ws = new WebSocket((location.protocol==='https:'?'wss':'ws')+`://${location.host}/ws/notifications`)
    ws.onmessage = (ev)=>{
      try{ const msg = JSON.parse(ev.data); if(msg?.type==='violation'){ new Notification('Violation detected', { body: `Score ${msg.score?.toFixed?.(2)??msg.score}` }) } }catch{}
    }
    return ()=>{ try{ws.close()}catch{} }
  },[])

  const start = () => {
    try{
      const url = `/violence/stream?prefer_sub=${preferSub ? 'true':'false'}`
      if (imgRef.current){ imgRef.current.src = url; setErr('') }
    }catch(e:any){ setErr(e?.message||'Failed to start stream') }
  }

  const stop = () => { if (imgRef.current) { imgRef.current.src = '' } }

  React.useEffect(()=>{ if (Notification && Notification.permission === 'default'){ Notification.requestPermission() } },[])

  return (
    <div className="panel">
      <h3 style={{marginTop:0}}>Violence Monitor</h3>
      <div style={{display:'flex',gap:8,alignItems:'center'}}>
        <label style={{display:'flex',alignItems:'center',gap:6}}>
          <input type="checkbox" checked={preferSub} onChange={e=>setPreferSub(e.target.checked)} /> Prefer substream (102)
        </label>
        <button className="btn" onClick={start}>Start Monitoring</button>
        <button className="btn secondary" onClick={stop}>Stop</button>
      </div>
      <div style={{marginTop:10}}>
        <img ref={imgRef} className="video" alt="MJPEG stream" />
      </div>
      {err && <div className="alert err" style={{marginTop:10}}>{err}</div>}
      <div className="alert warn" style={{marginTop:10}}>Only 15–20s clips are recorded per event. Notifications will appear when violations are detected.</div>
    </div>
  )
}
