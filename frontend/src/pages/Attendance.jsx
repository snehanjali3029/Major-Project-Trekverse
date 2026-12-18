import { useEffect, useMemo, useState } from 'react'
import { CalendarCheck, Save } from 'lucide-react'
import { api } from '../api'
import { Async, Badge, Callout, Empty, Field, Loading, PageHead, Panel, Select, useAsync, useToast } from '../components/ui'

const today = () => new Date().toISOString().slice(0, 10)

export default function Attendance() {
  const t = useToast()
  const meta = useAsync(() => api('/meta'), [])
  const [subject, setSubject] = useState(''); const [day, setDay] = useState(today())
  const [sheet, setSheet] = useState(null); const [rows, setRows] = useState([]); const [busy, setBusy] = useState(false); const [days, setDays] = useState([])
  const subs = useMemo(() => (meta.data?.subjects || []).filter((s) => s.mine), [meta.data])
  useEffect(() => { if (!subject && subs.length) setSubject(subs[0].code) }, [subs, subject])

  const load = () => {
    if (!subject) return
    setSheet(null)
    api(`/attendance/${subject}?day=${day}`).then((r) => { setSheet(r); setRows(r.rows) }).catch((e) => t.error(e.message))
    api(`/attendance/${subject}/days`).then(setDays).catch(() => {})
  }
  useEffect(load, [subject, day])

  const set = (id, v) => setRows(rows.map((r) => (r.student_id === id ? { ...r, present: v } : r)))
  const present = rows.filter((r) => r.present).length
  const save = async () => {
    setBusy(true)
    try { await api(`/attendance/${subject}`, { method: 'PUT', body: { day, records: rows.map((r) => ({ student_id: r.student_id, present: r.present })) } }); t.success(`Attendance saved for ${day}`); load() }
    catch (e) { t.error(e.message) } finally { setBusy(false) }
  }
  return (
    <>
      <PageHead title="Attendance" sub="Record a class register. Saving again for the same date updates it." />
      <Async state={meta}>{() => subs.length === 0 ? <Panel><Empty icon={CalendarCheck} title="No subjects assigned to you">An administrator can assign subjects under Administration.</Empty></Panel> : (
        <div className="grid g-main" style={{ alignItems: 'start' }}>
          <Panel title="Register" flush>
            <div className="row wrap" style={{ padding: 14, borderBottom: '1px solid var(--line-2)' }}>
              <div style={{ width: 260 }}><Field label="Subject"><Select value={subject} onChange={setSubject} options={subs.map((s) => ({ value: s.code, label: `${s.code} · ${s.name}` }))} /></Field></div>
              <div style={{ width: 170 }}><Field label="Date"><input className="input" type="date" max={today()} value={day} onChange={(e) => setDay(e.target.value)} /></Field></div>
            </div>
            {!sheet ? <Loading /> : <>
              {sheet.recorded && <div style={{ padding: '12px 14px 0' }}><Callout kind="info">A register already exists for this date. Saving will update it.</Callout></div>}
              <div className="row between wrap" style={{ padding: '12px 16px' }}>
                <span><b>{present}</b> present · <b>{rows.length - present}</b> absent · {rows.length ? Math.round(present / rows.length * 100) : 0}%</span>
                <span className="row"><button className="btn sm" onClick={() => setRows(rows.map((r) => ({ ...r, present: true })))}>All present</button><button className="btn sm" onClick={() => setRows(rows.map((r) => ({ ...r, present: false })))}>All absent</button></span></div>
              <div className="tbl-wrap" style={{ maxHeight: 520, overflow: 'auto' }}><table className="tbl dense"><thead><tr><th>Student</th><th className="r">Status</th></tr></thead><tbody>
                {rows.map((r) => <tr key={r.student_id}><td><b>{r.name}</b> <span className="muted small">{r.student_id}</span></td>
                  <td className="r"><div className="seg"><button className={'p' + (r.present ? ' on' : '')} onClick={() => set(r.student_id, true)}>Present</button><button className={'a' + (!r.present ? ' on' : '')} onClick={() => set(r.student_id, false)}>Absent</button></div></td></tr>)}</tbody></table></div>
              <div style={{ padding: 14, borderTop: '1px solid var(--line-2)' }}><button className="btn primary" disabled={busy || !rows.length} onClick={save}><Save size={16} />{busy ? 'Saving…' : 'Save attendance'}</button></div></>}
          </Panel>
          <Panel title="Recent sessions" flush>{days.length === 0 ? <Empty title="No sessions yet" /> : <table className="tbl dense"><thead><tr><th>Date</th><th className="r">Present</th><th className="r">%</th></tr></thead><tbody>
            {days.map((d) => <tr key={d.day} className="click" onClick={() => setDay(d.day)}><td>{d.day}</td><td className="r">{d.present}/{d.total}</td><td className="r">{d.pct}%</td></tr>)}</tbody></table>}</Panel>
        </div>)}
      </Async>
    </>
  )
}
