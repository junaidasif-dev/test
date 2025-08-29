import React from 'react'

export const EntryVerification: React.FC = () => {
  const [active, setActive] = React.useState(false)
  const [result, setResult] = React.useState<any>(null)
  const [err, setErr] = React.useState<string>('')
  const [showPreview, setShowPreview] = React.useState(false)
  const [showIssue, setShowIssue] = React.useState(false)
  const [issueMsg, setIssueMsg] = React.useState('')
  const imgRef = React.useRef<HTMLImageElement>(null)
  const pollRef = React.useRef<number | null>(null)
  const lastRecognizedId = React.useRef<string | null>(null)
  const audioRef = React.useRef<HTMLAudioElement | null>(null)
  const CONF_THRESHOLD = 0.70

  // Clear any polling when component unmounts
  React.useEffect(()=>{
    return () => { if (pollRef.current) { window.clearInterval(pollRef.current); pollRef.current = null } }
  },[])

  // Manual start/stop now; no auto-start on mount

  const start = async () => {
    try {
      setErr('')
      setActive(true)
      // show live MJPEG preview in a dialog using the existing violence stream
      setShowPreview(true)
      setTimeout(()=>{
        if (imgRef.current) {
          imgRef.current.src = '/violence/stream?prefer_sub=true'
        }
      }, 50)
      // begin periodic recognition snapshots
      if (!pollRef.current) {
        pollRef.current = window.setInterval(captureAndVerify, 2500)
      }
    } catch (e:any) { setErr(e?.message||'Failed to start') }
  }

  const stop = () => {
    setActive(false)
    setShowPreview(false)
    if (imgRef.current) imgRef.current.src = ''
    if (pollRef.current) { window.clearInterval(pollRef.current); pollRef.current = null }
  }

  // Ask backend to grab a single frame from RTSP and recognize
  const captureAndVerify = async () => {
    try {
      const res = await fetch('/recognition/snapshot-recognize?prefer_sub=true')
      const json = await res.json()
      setResult(json)
      const conf = typeof json?.confidence === 'number' ? json.confidence : 0
      // Decide outcome
      if (json?.recognized && conf >= CONF_THRESHOLD) {
        if (json?.student_id && lastRecognizedId.current !== json.student_id) {
            lastRecognizedId.current = json.student_id
            try { audioRef.current?.play().catch(()=>{}) } catch {}
        }
        // keep polling for next person automatically (no modal)
      } else {
        // Pause polling and show issue modal
        if (pollRef.current) { window.clearInterval(pollRef.current); pollRef.current = null }
        let message = 'Face not recognized. Please adjust position and try again.'
        if (json?.message) message = json.message
        if (json?.recognized && conf < CONF_THRESHOLD) {
          message = `Confidence (${conf.toFixed(2)}) below required ${CONF_THRESHOLD.toFixed(2)}. Please try again.`
        }
        setIssueMsg(message)
        setShowIssue(true)
      }
    } catch (e:any) { setErr(e?.message||'Verification failed') }
  }

  const resumeAfterIssue = () => {
    setShowIssue(false)
    setIssueMsg('')
    setResult(null)
    if (active && !pollRef.current) {
      pollRef.current = window.setInterval(captureAndVerify, 2500)
    }
  }

  return (
    <div className="grid" style={{gridTemplateColumns:'1fr 360px'}}>
      <div className="panel">
        <h3 style={{marginTop:0}}>Entry Verification</h3>
        <div className="alert warn" style={{marginBottom:10}}>
          Click Start to open preview and begin continuous recognition. Click Stop to halt it.
        </div>
        <div style={{display:'flex', gap:8}}>
          {!active ? (
            <button className="btn" onClick={start}>Start</button>
          ) : (
            <button className="btn secondary" onClick={stop}>Stop</button>
          )}
          <button className="btn" onClick={()=>setShowPreview(true)}>Show Preview</button>
        </div>
        {err && <div className="alert err" style={{marginTop:10}}>{err}</div>}
      </div>
      <div className="panel">
        <h3 style={{marginTop:0}}>Result</h3>
        {!result && <div className="alert warn">Waiting for a face...</div>}
        {result && (
          result.recognized ? (
            <div className="alert ok">Recognized: {result.name} ({result.roll_no}) — confidence {result.confidence?.toFixed?.(2)}</div>
          ) : (
            <div className="alert err">{result.message || 'Unknown person'}</div>
          )
        )}
        {result?.image_url && (
          <div style={{marginTop:10}}>
            <img src={result.image_url} alt="profile" style={{width:180,borderRadius:8,border:'1px solid #1f2749'}}/>
          </div>
        )}
      </div>

      {showPreview && (
        <div className="modal" onClick={()=>setShowPreview(false)}>
          <div className="modal-body" onClick={e=>e.stopPropagation()}>
            <div style={{display:'flex',justifyContent:'space-between',alignItems:'center',marginBottom:8}}>
              <h3 style={{margin:0}}>Camera Preview</h3>
              <button className="btn secondary" onClick={()=>setShowPreview(false)}>Close</button>
            </div>
            <img ref={imgRef} className="video" alt="RTSP Preview" />
          </div>
        </div>
      )}
      {showIssue && (
        <div className="modal" role="dialog" aria-modal="true" aria-labelledby="issue-title">
          <div className="modal-body" style={{maxWidth:480}}>
            <h3 id="issue-title" style={{marginTop:0}}>Verification Notice</h3>
            <p style={{lineHeight:1.5,marginTop:0}}>{issueMsg}</p>
            <ul style={{marginTop:0,paddingLeft:'1.1rem',fontSize:'.75rem',opacity:.8}}>
              <li>Face forward, adequate lighting</li>
              <li>Keep camera area clear</li>
              <li>Hold still briefly</li>
            </ul>
            <div style={{display:'flex',justifyContent:'flex-end',gap:8,marginTop:12}}>
              <button className="btn" onClick={resumeAfterIssue}>Continue</button>
            </div>
          </div>
        </div>
      )}
  {/* Audio cue element (short chime) */}
  <audio ref={audioRef} preload="auto" src="data:audio/wav;base64,UklGRiQAAABXQVZFZm10IBAAAAABAAEAESsAACJWAAACABAAZGF0YQAAAAA="> </audio>
    </div>
  )
}
