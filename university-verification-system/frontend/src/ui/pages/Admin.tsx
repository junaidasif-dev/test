import React from 'react'

type Student = {
  id: string
  name: string
  roll_no: string
  image_url?: string
}

const Admin: React.FC = () => {
  const [rollQuery, setRollQuery] = React.useState('')
  const [found, setFound] = React.useState<Student | null>(null)
  const [list, setList] = React.useState<Student[]>([])
  const [err, setErr] = React.useState('')
  const [createdInfo, setCreatedInfo] = React.useState<{id:string,name:string,roll_no:string}|null>(null)

  const refresh = React.useCallback(()=>{
    fetch('/students').then(r=>r.json()).then(setList).catch(()=>{})
  },[])
  React.useEffect(()=>{ refresh() },[refresh])

  const searchByRoll = async () => {
    setErr('')
    setFound(null)
    try{
      const res = await fetch(`/students/roll-no/${encodeURIComponent(rollQuery)}`)
      if (!res.ok) throw new Error('Not found')
      const s = await res.json()
      setFound(s)
    }catch(e:any){ setErr(e?.message||'Search failed') }
  }

  const onCreate = async (e: React.FormEvent<HTMLFormElement>) => {
    e.preventDefault()
    setErr('')
    const formEl = e.currentTarget // cache before awaiting (SyntheticEvent pooling)
    const fd = new FormData(formEl)
    const name = fd.get('name') as string
    const roll_no = fd.get('roll_no') as string
    try{
      const res = await fetch('/students/upload-image', { method:'POST', body: fd })
      if (!res.ok) throw new Error(await res.text())
      const id = await res.json()
      setCreatedInfo({ id, name, roll_no })
      refresh()
      formEl.reset()
    }catch(e:any){ setErr(e?.message||'Create failed') }
  }

  const onUpdate = async (id: string, patch: Partial<Student>) => {
    setErr('')
    try{
      const res = await fetch(`/students/${id}`, { method:'PUT', headers:{'Content-Type':'application/json'}, body: JSON.stringify(patch) })
      if (!res.ok) throw new Error(await res.text())
      refresh()
    }catch(e:any){ setErr(e?.message||'Update failed') }
  }

  const onDelete = async (id: string) => {
    setErr('')
    try{
      const res = await fetch(`/students/${id}`, { method:'DELETE' })
      if (!res.ok) throw new Error(await res.text())
      refresh()
    }catch(e:any){ setErr(e?.message||'Delete failed') }
  }

  const onUpdateImage = async (e: React.FormEvent<HTMLFormElement>, id: string) => {
    e.preventDefault()
    setErr('')
    const formEl = e.currentTarget
    const fd = new FormData(formEl)
    try{
      const res = await fetch(`/students/${id}/image`, { method:'PUT', body: fd })
      if (!res.ok) throw new Error(await res.text())
      refresh()
      formEl.reset()
    }catch(e:any){ setErr(e?.message||'Image update failed') }
  }

  return (
    <div className="grid" style={{gridTemplateColumns:'1fr 1fr'}}>
      <div className="panel">
        <h3 style={{marginTop:0}}>Search by Roll No</h3>
        <div style={{display:'flex',gap:8}}>
          <input className="input" placeholder="Roll No" value={rollQuery} onChange={e=>setRollQuery(e.target.value)} />
          <button className="btn" onClick={searchByRoll}>Search</button>
        </div>
        {found && (
          <div className="card" style={{marginTop:10}}>
            <div style={{display:'flex',gap:12,alignItems:'center'}}>
              {found.image_url && <img src={found.image_url} style={{width:72,height:72,objectFit:'cover',borderRadius:8,border:'1px solid #1f2749'}}/>}
              <div>
                <div style={{fontWeight:700}}>{found.name}</div>
                <div style={{opacity:.75}}>Roll: {found.roll_no}</div>
              </div>
            </div>
          </div>
        )}
      </div>

      <div className="panel">
        <h3 style={{marginTop:0}}>Add New Candidate</h3>
        <form onSubmit={onCreate} style={{display:'grid',gap:8}}>
          <input className="input" name="name" placeholder="Name" required />
          <input className="input" name="roll_no" placeholder="Roll No" required />
          <input type="file" name="image" accept="image/*" required />
          <button className="btn" type="submit">Create</button>
        </form>
      </div>

      <div className="panel" style={{gridColumn:'1 / -1'}}>
        <h3 style={{marginTop:0}}>Manage Students</h3>
        {err && <div className="alert err" style={{marginBottom:10}}>{err}</div>}
        <table className="table">
          <thead><tr><th>Photo</th><th>Name</th><th>Roll</th><th>Actions</th></tr></thead>
          <tbody>
            {list.map(s => (
              <tr key={s.id}>
                <td>{s.image_url ? <img src={s.image_url} style={{width:48,height:48,objectFit:'cover',borderRadius:6}}/>: '-'}</td>
                <td>{s.name}</td>
                <td>{s.roll_no}</td>
                <td>
                  <div style={{display:'flex',gap:6,flexWrap:'wrap'}}>
                    <button className="btn secondary" onClick={()=>onUpdate(s.id, { name: prompt('New name', s.name) || s.name })}>Rename</button>
                    <button className="btn secondary" onClick={()=>onUpdate(s.id, { roll_no: prompt('New roll no', s.roll_no) || s.roll_no })}>Change Roll</button>
                    <form onSubmit={(e)=>onUpdateImage(e, s.id)}>
                      <input type="file" name="image" accept="image/*" required />
                      <button className="btn secondary" type="submit">Update Image</button>
                    </form>
                    <button className="btn" style={{background:'#8e2b2b'}} onClick={()=>onDelete(s.id)}>Delete</button>
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {createdInfo && (
        <div className="modal" role="dialog" aria-modal="true" aria-labelledby="created-title">
          <div className="modal-body fade-in" style={{maxWidth:480}}>
            <h3 id="created-title" style={{marginTop:0,marginBottom:8}}>Candidate Added</h3>
            <p style={{marginTop:0,lineHeight:1.5}}>
              <strong>{createdInfo.name}</strong> (Roll <code style={{background:'var(--bg-soft)',padding:'2px 4px',borderRadius:4}}>{createdInfo.roll_no}</code>) has been successfully registered.<br/>
              Their face embedding has been stored and they are now eligible for automated verification.
            </p>
            <div style={{display:'flex',justifyContent:'flex-end',gap:8,marginTop:14}}>
              <button className="btn secondary" onClick={()=>setCreatedInfo(null)}>Close</button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}

export default Admin
