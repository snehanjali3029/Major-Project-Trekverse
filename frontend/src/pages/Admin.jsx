import { useState } from 'react'
import { Plus, Trash2 } from 'lucide-react'
import { api } from '../api'
import { Async, Badge, Callout, Empty, Field, Modal, PageHead, Panel, Select, Tabs, useAsync, useToast } from '../components/ui'

/* ---------- Users ---------- */
function Users() {
  const t = useToast(); const s = useAsync(() => api('/users'), []); const [add, setAdd] = useState(false); const [secret, setSecret] = useState(null)
  const [f, setF] = useState({ username: '', full_name: '', email: '', role: 'faculty', dept: 'CSE' })
  const create = () => api('/users', { method: 'POST', body: f }).then((r) => { setSecret(r); setAdd(false); s.reload() }).catch((e) => t.error(e.message))
  const patch = (u, body) => api(`/users/${u}`, { method: 'PATCH', body }).then((r) => { if (r.temporary_password) setSecret({ username: u, temporary_password: r.temporary_password }); else t.success('Updated'); s.reload() }).catch((e) => t.error(e.message))
  return (
    <div className="stack">
      {secret && <Callout kind="warn">Temporary password for <b>{secret.username}</b>: <span className="mono-pw">{secret.temporary_password}</span> — shown once. They must change it at first sign-in. <button className="btn sm ghost" onClick={() => setSecret(null)}>Dismiss</button></Callout>}
      <Panel title="Staff accounts" flush actions={<button className="btn primary sm" onClick={() => setAdd(true)}><Plus size={14} />Add staff</button>}>
        <Async state={s}>{(list) => <div className="tbl-wrap"><table className="tbl"><thead><tr><th>User</th><th>Role</th><th>Subjects</th><th>Status</th><th></th></tr></thead><tbody>
          {list.map((u) => <tr key={u.username}><td><b>{u.full_name || u.username}</b><div className="small muted">{u.username}</div></td><td style={{ textTransform: 'capitalize' }}>{u.role}</td><td>{u.subjects.join(', ') || '–'}</td>
            <td><Badge value={u.active ? 'Low' : 'High'} label={u.active ? 'Active' : 'Disabled'} /></td>
            <td className="r"><div className="row" style={{ justifyContent: 'flex-end' }}><button className="btn sm" onClick={() => patch(u.username, { reset_password: true })}>Reset password</button><button className="btn sm" onClick={() => patch(u.username, { active: !u.active })}>{u.active ? 'Disable' : 'Enable'}</button></div></td></tr>)}</tbody></table></div>}</Async>
      </Panel>
      {add && <Modal title="Add staff account" onClose={() => setAdd(false)} footer={<><button className="btn" onClick={() => setAdd(false)}>Cancel</button><button className="btn primary" disabled={f.username.length < 3} onClick={create}>Create account</button></>}>
        <div className="form-grid">
          <Field label="Username"><input className="input" value={f.username} onChange={(e) => setF({ ...f, username: e.target.value })} /></Field>
          <Field label="Full name"><input className="input" value={f.full_name} onChange={(e) => setF({ ...f, full_name: e.target.value })} /></Field>
          <Field label="Email"><input className="input" type="email" value={f.email} onChange={(e) => setF({ ...f, email: e.target.value })} /></Field>
          <Field label="Role"><Select value={f.role} onChange={(v) => setF({ ...f, role: v })} options={['faculty', 'admin']} /></Field>
          <Field label="Department"><input className="input" value={f.dept} onChange={(e) => setF({ ...f, dept: e.target.value })} /></Field></div>
        <p className="small muted mt">A temporary password is generated and shown once.</p></Modal>}
    </div>
  )
}

/* ---------- Academic structure ---------- */
function Structure() {
  const t = useToast(); const s = useAsync(() => api('/meta'), [])
  const [dept, setDept] = useState(''); const [sem, setSem] = useState(''); const [sub, setSub] = useState(null)
  const run = (p) => p.then(() => { t.success('Saved'); s.reload() }).catch((e) => t.error(e.message))
  return (
    <Async state={s}>{(m) => (
      <div className="stack">
        <div className="grid g2">
          <Panel title="Departments"><div className="row wrap">{m.departments.map((d) => <span key={d} className="chip row" style={{ gap: 6 }}>{d}<button className="btn ghost sm" style={{ padding: 2 }} aria-label={`Remove ${d}`} onClick={() => run(api('/departments/' + encodeURIComponent(d), { method: 'DELETE' }))}><Trash2 size={13} /></button></span>)}</div>
            <div className="row mt"><input className="input" placeholder="New department" value={dept} onChange={(e) => setDept(e.target.value)} /><button className="btn" disabled={!dept.trim()} onClick={() => run(api('/departments', { method: 'POST', body: { name: dept } }).then(() => setDept('')))}>Add</button></div></Panel>
          <Panel title="Semesters"><div className="row wrap">{m.semesters.map((x) => <span key={x.number} className="chip row" style={{ gap: 6 }}>{x.label || 'Sem ' + x.number}<button className="btn ghost sm" style={{ padding: 2 }} aria-label={`Remove semester ${x.number}`} onClick={() => run(api('/semesters/' + x.number, { method: 'DELETE' }))}><Trash2 size={13} /></button></span>)}</div>
            <div className="row mt"><input className="input" type="number" min="1" max="12" placeholder="Number" value={sem} onChange={(e) => setSem(e.target.value)} /><button className="btn" disabled={!sem} onClick={() => run(api('/semesters', { method: 'POST', body: { number: +sem } }).then(() => setSem('')))}>Add</button></div></Panel>
        </div>
        <Panel title="Subjects and faculty assignment" flush actions={<button className="btn primary sm" onClick={() => setSub({ code: '', name: '', dept: m.departments[0], semester: 5, faculty: '', isNew: true })}><Plus size={14} />Add subject</button>}>
          <div className="tbl-wrap"><table className="tbl"><thead><tr><th>Code</th><th>Subject</th><th>Department</th><th className="r">Sem</th><th>Faculty</th><th></th></tr></thead><tbody>
            {m.subjects.map((x) => <tr key={x.code}><td><b>{x.code}</b></td><td>{x.name}</td><td>{x.dept}</td><td className="r">{x.semester}</td><td>{x.faculty_name || <span className="faint">Unassigned</span>}</td>
              <td className="r"><button className="btn sm" onClick={() => setSub({ ...x, faculty: x.faculty || '' })}>Edit</button></td></tr>)}</tbody></table></div></Panel>
        {sub && <Modal title={sub.isNew ? 'Add subject' : `Edit ${sub.code}`} onClose={() => setSub(null)} footer={<>
          {!sub.isNew && <button className="btn danger" style={{ marginRight: 'auto' }} onClick={() => run(api('/subjects/' + sub.code, { method: 'DELETE' }).then(() => setSub(null)))}>Delete</button>}
          <button className="btn" onClick={() => setSub(null)}>Cancel</button>
          <button className="btn primary" disabled={!sub.code || !sub.name} onClick={() => run((sub.isNew ? api('/subjects', { method: 'POST', body: { ...sub, faculty: sub.faculty || null } }) : api('/subjects/' + sub.code, { method: 'PUT', body: { ...sub, faculty: sub.faculty || null } })).then(() => setSub(null)))}>Save</button></>}>
          <div className="form-grid">
            <Field label="Code"><input className="input" disabled={!sub.isNew} value={sub.code} onChange={(e) => setSub({ ...sub, code: e.target.value })} /></Field>
            <Field label="Name"><input className="input" value={sub.name} onChange={(e) => setSub({ ...sub, name: e.target.value })} /></Field>
            <Field label="Department"><Select value={sub.dept} onChange={(v) => setSub({ ...sub, dept: v })} options={m.departments} /></Field>
            <Field label="Semester"><Select value={sub.semester} onChange={(v) => setSub({ ...sub, semester: +v })} options={m.semesters.map((x) => x.number)} /></Field>
            <Field label="Faculty"><Select value={sub.faculty} onChange={(v) => setSub({ ...sub, faculty: v })} placeholder="Unassigned" options={m.faculty.map((f) => ({ value: f.username, label: f.name }))} /></Field></div></Modal>}
      </div>)}</Async>
  )
}

/* ---------- Settings ---------- */
function Settings() {
  const t = useToast(); const s = useAsync(() => api('/settings'), []); const [f, setF] = useState(null)
  const cur = f || s.data
  const fields = [['attendance_threshold', 'Attendance threshold (%)', 'Below this, attendance is flagged'], ['high_risk_score', 'High-risk estimate below', 'Estimated final marks under this are a strong indicator'], ['moderate_risk_score', 'Moderate-risk estimate below', 'Must be above the high-risk cut-off'], ['internal_alert', 'Low internal marks alert (/40)', 'Internal marks below this raise an alert']]
  return (
    <Async state={s}>{() => (
      <Panel title="Thresholds and risk bands"><div className="stack" style={{ maxWidth: 520 }}>
        <Callout kind="info">Bands are configurable and support human review. They must not be used as automatic disciplinary decisions.</Callout>
        {fields.map(([k, l, h]) => <Field key={k} label={l} hint={h}><input className="input" type="number" value={cur[k]} onChange={(e) => setF({ ...cur, [k]: +e.target.value })} /></Field>)}
        <div><button className="btn primary" disabled={!f} onClick={() => api('/settings', { method: 'PUT', body: f }).then((r) => { t.success('Settings saved'); setF(null); s.setData(r) }).catch((e) => t.error(e.message))}>Save settings</button></div></div></Panel>)}</Async>
  )
}

/* ---------- Audit ---------- */
function Audit() {
  const s = useAsync(() => api('/audit?limit=200'), [])
  return <Panel title="Audit log" flush><Async state={s}>{(rows) => rows.length === 0 ? <Empty title="No activity" /> : <div className="tbl-wrap" style={{ maxHeight: 560, overflow: 'auto' }}><table className="tbl dense"><thead><tr><th>Time (UTC)</th><th>User</th><th>Action</th><th>Detail</th></tr></thead><tbody>
    {rows.map((r, i) => <tr key={i}><td className="small">{r.at}</td><td>{r.username}</td><td><span className="chip">{r.action}</span></td><td className="small muted">{r.detail}</td></tr>)}</tbody></table></div>}</Async></Panel>
}

export default function Admin() {
  const [tab, setTab] = useState('users')
  return (
    <>
      <PageHead title="Administration" sub="Users, academic structure, thresholds and system activity." />
      <Tabs tabs={[{ id: 'users', label: 'Staff accounts' }, { id: 'structure', label: 'Academic structure' }, { id: 'settings', label: 'Settings' }, { id: 'audit', label: 'Audit log' }]} value={tab} onChange={setTab} />
      {tab === 'users' && <Users />}{tab === 'structure' && <Structure />}{tab === 'settings' && <Settings />}{tab === 'audit' && <Audit />}
    </>
  )
}
