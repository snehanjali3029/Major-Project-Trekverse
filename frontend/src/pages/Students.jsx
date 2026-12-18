import { useMemo, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { Plus, Search, Users } from 'lucide-react'
import { api, download } from '../api'
import { useAuth } from '../auth'
import { Async, Avatar, Badge, Callout, Empty, Field, Modal, PageHead, Panel, Select, fmt, useAsync, useToast } from '../components/ui'

function AddStudent({ meta, onClose, onDone }) {
  const t = useToast()
  const [f, setF] = useState({ id: '', name: '', dept: meta.departments[0] || '', semester: 5, prev_cgpa: 7, backlogs: 0, email: '' })
  const [res, setRes] = useState(null); const [busy, setBusy] = useState(false)
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value })
  const save = async () => {
    setBusy(true)
    try { setRes(await api('/students', { method: 'POST', body: { ...f, semester: +f.semester, prev_cgpa: +f.prev_cgpa, backlogs: +f.backlogs } })); onDone() }
    catch (e) { t.error(e.message) } finally { setBusy(false) }
  }
  return (
    <Modal title="Add student" onClose={onClose} footer={res ? <button className="btn primary" onClick={onClose}>Done</button> : <><button className="btn" onClick={onClose}>Cancel</button><button className="btn primary" disabled={busy || !f.id || !f.name} onClick={save}>Create student</button></>}>
      {res ? <div className="stack"><Callout kind="ok">Student <b>{res.id}</b> created and enrolled in {res.enrolled.length} subject(s).</Callout>
        <p>Share this one-time temporary password with the student: <span className="mono-pw">{res.temporary_password}</span></p><p className="small muted">They will be asked to change it after signing in. Record marks and attendance next.</p></div> :
        <div className="form-grid">
          <Field label="Student ID"><input className="input" value={f.id} onChange={set('id')} /></Field>
          <Field label="Full name"><input className="input" value={f.name} onChange={set('name')} /></Field>
          <Field label="Department"><Select value={f.dept} onChange={(v) => setF({ ...f, dept: v })} options={meta.departments} /></Field>
          <Field label="Semester"><Select value={f.semester} onChange={(v) => setF({ ...f, semester: v })} options={meta.semesters.map((s) => s.number)} /></Field>
          <Field label="Previous CGPA" hint="0 – 10"><input className="input" type="number" min="0" max="10" step="0.01" value={f.prev_cgpa} onChange={set('prev_cgpa')} /></Field>
          <Field label="Backlogs"><input className="input" type="number" min="0" value={f.backlogs} onChange={set('backlogs')} /></Field>
          <Field label="Email (optional)"><input className="input" type="email" value={f.email} onChange={set('email')} /></Field>
          <p className="small muted" style={{ gridColumn: '1/-1' }}>The student is enrolled in subjects that match their department and semester. Change enrolments later from the student record.</p>
        </div>}
    </Modal>
  )
}

export default function Students() {
  const { user } = useAuth(); const nav = useNavigate(); const t = useToast()
  const s = useAsync(() => Promise.all([api('/students'), api('/meta')]).then(([list, meta]) => ({ list, meta })), [])
  const [q, setQ] = useState(''); const [dept, setDept] = useState(''); const [band, setBand] = useState(''); const [add, setAdd] = useState(false)
  const rows = useMemo(() => (s.data?.list || []).filter((r) => (!q || (r.name + r.id).toLowerCase().includes(q.toLowerCase())) && (!dept || r.dept === dept) && (!band || r.band === band)), [s.data, q, dept, band])
  return (
    <>
      <PageHead title={user.role === 'admin' ? 'Students' : 'My students'} sub="Search, filter and open a student record. Estimates support faculty review and are not decisions.">
        <button className="btn" onClick={() => download('/reports/department.csv', 'students.csv').catch((e) => t.error(e.message))}>Export CSV</button>
        {user.role === 'admin' && <button className="btn primary" onClick={() => setAdd(true)}><Plus size={16} />Add student</button>}
      </PageHead>
      <Async state={s}>{({ list, meta }) => (
        <Panel flush>
          <div className="row wrap" style={{ padding: 14, borderBottom: '1px solid var(--line-2)' }}>
            <div className="search"><Search size={16} /><input className="input" placeholder="Search name or ID" value={q} onChange={(e) => setQ(e.target.value)} aria-label="Search students" /></div>
            <div style={{ width: 150 }}><Select value={dept} onChange={setDept} placeholder="All departments" options={meta.departments} aria-label="Department" /></div>
            <div style={{ width: 150 }}><Select value={band} onChange={setBand} placeholder="All bands" options={['High', 'Moderate', 'Low']} aria-label="Support band" /></div>
            <span className="muted small">{rows.length} of {list.length}</span>
          </div>
          {rows.length === 0 ? <Empty icon={Users} title="No students match">Adjust the filters or search.</Empty> :
            <div className="tbl-wrap"><table className="tbl"><thead><tr><th>Student</th><th>Department</th><th className="r">Semester</th><th className="r">Prev. CGPA</th><th className="r">Attendance</th><th className="r">Estimate</th><th>Band</th></tr></thead><tbody>
              {rows.map((r) => (
                <tr key={r.id} className="click" onClick={() => nav('/students/' + r.id)}>
                  <td><div className="row"><Avatar small name={r.name} /><div><b>{r.name}</b><div className="small muted">{r.id}</div></div></div></td>
                  <td>{r.dept}</td><td className="r">{r.semester}</td><td className="r">{fmt(r.prev_cgpa, 2)}</td>
                  <td className="r">{r.attendance != null ? fmt(r.attendance) + '%' : '–'}</td><td className="r">{fmt(r.estimate)}</td><td><Badge value={r.band} /></td></tr>))}
            </tbody></table></div>}
          {add && <AddStudent meta={meta} onClose={() => setAdd(false)} onDone={s.reload} />}
        </Panel>
      )}</Async>
    </>
  )
}
