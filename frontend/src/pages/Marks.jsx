import { useEffect, useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import { ClipboardList, Save, Upload } from 'lucide-react'
import { api } from '../api'
import { Async, Callout, Empty, Field, Loading, PageHead, Panel, Select, useAsync, useToast } from '../components/ui'

const LIM = { internal: 40, quiz: 10, assignment: 10 }

export default function Marks() {
  const t = useToast()
  const meta = useAsync(() => api('/meta'), [])
  const [subject, setSubject] = useState(''); const [rows, setRows] = useState(null); const [orig, setOrig] = useState(''); const [busy, setBusy] = useState(false)
  const subs = useMemo(() => (meta.data?.subjects || []).filter((s) => s.mine), [meta.data])
  useEffect(() => { if (!subject && subs.length) setSubject(subs[0].code) }, [subs, subject])
  const load = () => subject && api(`/subjects/${subject}/roster`).then((r) => { setRows(r); setOrig(JSON.stringify(r.map(marksOf))) }).catch((e) => t.error(e.message))
  useEffect(() => { setRows(null); load() }, [subject])

  const marksOf = (r) => [r.internal, r.quiz, r.assignment]
  const dirty = rows && JSON.stringify(rows.map(marksOf)) !== orig
  const bad = (r, k) => r[k] !== null && r[k] !== '' && !(r[k] >= 0 && r[k] <= LIM[k])
  const invalid = rows?.some((r) => Object.keys(LIM).some((k) => bad(r, k)))
  const set = (id, k, v) => setRows(rows.map((r) => (r.student_id === id ? { ...r, [k]: v === '' ? null : +v } : r)))
  const save = async () => {
    setBusy(true)
    try { await api(`/subjects/${subject}/marks`, { method: 'PUT', body: { rows: rows.map((r) => ({ student_id: r.student_id, internal: r.internal, quiz: r.quiz, assignment: r.assignment })) } }); t.success('Marks saved'); load() }
    catch (e) { t.error(e.message) } finally { setBusy(false) }
  }
  return (
    <>
      <PageHead title="Marks" sub="Edit marks for your subjects directly, or import a whole class from a file.">
        <Link className="btn" to="/import"><Upload size={16} />Import from file</Link>
        <button className="btn primary" disabled={!dirty || invalid || busy} onClick={save}><Save size={16} />{busy ? 'Saving…' : 'Save changes'}</button></PageHead>
      <Async state={meta}>{() => subs.length === 0 ? <Panel><Empty icon={ClipboardList} title="No subjects assigned to you" /></Panel> : (
        <Panel flush>
          <div style={{ padding: 14, borderBottom: '1px solid var(--line-2)', maxWidth: 340 }}><Field label="Subject"><Select value={subject} onChange={setSubject} options={subs.map((s) => ({ value: s.code, label: `${s.code} · ${s.name}` }))} /></Field></div>
          {invalid && <div style={{ padding: '12px 14px 0' }}><Callout kind="bad">Some values are outside the allowed range (internal 0–40, quiz 0–10, assignment 0–10). Fix the highlighted cells to save.</Callout></div>}
          {!rows ? <Loading /> : rows.length === 0 ? <Empty title="No students enrolled" /> :
            <div className="tbl-wrap"><table className="tbl dense"><thead><tr><th>Student</th><th className="r">Internal /40</th><th className="r">Quiz /10</th><th className="r">Assignment /10</th><th className="r">Attendance</th></tr></thead><tbody>
              {rows.map((r) => <tr key={r.student_id}><td><b>{r.name}</b> <span className="muted small">{r.student_id}</span></td>
                {Object.keys(LIM).map((k) => <td key={k} className="r"><input className={'input num-in' + (bad(r, k) ? ' bad' : '')} type="number" step="0.5" value={r[k] ?? ''} onChange={(e) => set(r.student_id, k, e.target.value)} aria-label={`${k} for ${r.name}`} /></td>)}
                <td className="r">{r.attendance_pct != null ? r.attendance_pct + '%' : '–'}</td></tr>)}</tbody></table></div>}
        </Panel>)}
      </Async>
    </>
  )
}
