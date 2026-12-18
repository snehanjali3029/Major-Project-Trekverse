import { useEffect, useRef, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { Bar, BarChart, CartesianGrid, Cell, Line, LineChart, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { ArrowLeft, Download, RefreshCw, Save } from 'lucide-react'
import { api, download } from '../api'
import { useAuth } from '../auth'
import { Async, Avatar, Badge, Callout, Empty, Field, Panel, Select, Tabs, bandColor, fmt, useAsync, useToast } from '../components/ui'
import { C } from './Dashboard'

/* ---------------- Overview ---------------- */
function Overview({ d }) {
  const p = d.prediction
  return (
    <div className="stack">
      {d.alerts.filter((a) => a.type !== 'deadline').length > 0 && (
        <Callout kind="warn"><b>{d.alerts.filter((a) => a.type !== 'deadline').length} item(s) to look at</b>
          <ul style={{ margin: '6px 0 0', paddingLeft: 18 }}>{d.alerts.filter((a) => a.type !== 'deadline').slice(0, 5).map((a, i) => <li key={i}>{a.message}</li>)}</ul></Callout>)}
      <div className="grid g3">
        <Panel title="Attendance"><div className="est" style={{ fontSize: 38 }}>{d.overall_attendance != null ? d.overall_attendance + '%' : '–'}</div><div className="small muted mt-s">Threshold {d.settings.attendance_threshold}%</div></Panel>
        <Panel title="Estimated final marks"><div className="est" style={{ fontSize: 38 }}>{p ? p.estimate : '–'}</div><div className="small muted mt-s">{p ? `likely ${p.low} – ${p.high}` : 'Needs marks and attendance'}</div></Panel>
        <Panel title="Support band"><div style={{ marginTop: 6 }}><Badge value={p?.band} /></div><div className="small muted mt-s">{p ? p.reasons[0] || 'No elevated indicators' : 'Not available yet'}</div></Panel>
      </div>
      <Panel title="Subjects" flush>
        {d.subjects.length === 0 ? <Empty title="Not enrolled in any subject" /> :
          <div className="tbl-wrap"><table className="tbl"><thead><tr><th>Subject</th><th className="r">Internal /40</th><th className="r">Quiz /10</th><th className="r">Assignment /10</th><th className="r">Attendance</th><th className="r">Classes to reach target</th></tr></thead><tbody>
            {d.subjects.map((s) => (
              <tr key={s.code}><td><b>{s.name}</b><div className="small muted">{s.code}</div></td>
                <td className="r">{fmt(s.internal)}</td><td className="r">{fmt(s.quiz)}</td><td className="r">{fmt(s.assignment)}</td>
                <td className="r">{s.held ? <>{s.attendance_pct}% <span className="faint small">({s.attended}/{s.held})</span></> : '–'}</td>
                <td className="r">{s.held ? (s.classes_needed > 0 ? <Badge value="Moderate" label={`${s.classes_needed} more`} /> : <Badge value="Low" label="On track" />) : '–'}</td></tr>))}
          </tbody></table></div>}
      </Panel>
      <div className="grid g2">
        <Panel title="Attendance trend">{d.attendance_trend.length ? <ResponsiveContainer width="100%" height={220}>
          <LineChart data={d.attendance_trend} margin={{ left: -14 }}><CartesianGrid stroke={C.grid} vertical={false} /><XAxis dataKey="month" fontSize={12} /><YAxis domain={[0, 100]} fontSize={12} unit="%" /><Tooltip />
            <ReferenceLine y={d.settings.attendance_threshold} stroke="#B3261E" strokeDasharray="4 4" /><Line isAnimationActive={false} dataKey="pct" name="Attendance %" stroke={C.teal} strokeWidth={2.5} dot={{ r: 4 }} /></LineChart></ResponsiveContainer> : <Empty title="No attendance recorded" />}</Panel>
        <Panel title="Semester results">{d.results.length ? <ResponsiveContainer width="100%" height={220}>
          <LineChart data={d.results} margin={{ left: -14 }}><CartesianGrid stroke={C.grid} vertical={false} /><XAxis dataKey="semester" fontSize={12} /><YAxis domain={[0, 10]} fontSize={12} /><Tooltip /><Line isAnimationActive={false} dataKey="sgpa" name="SGPA" stroke={C.ink} strokeWidth={2.5} dot={{ r: 4 }} /></LineChart></ResponsiveContainer> : <Empty title="No semester results yet" />}</Panel>
      </div>
    </div>
  )
}

/* ---------------- Prediction ---------------- */
const SLIDERS = [['attendance', 'Attendance %', 0, 100, 1], ['internal', 'Average internal (/40)', 0, 40, .5], ['quiz', 'Average quiz (/10)', 0, 10, .5], ['assignment', 'Average assignment (/10)', 0, 10, .5]]

function Prediction({ d, sid, staff, reload }) {
  const t = useToast(); const p = d.prediction
  const [vals, setVals] = useState(p ? Object.fromEntries(SLIDERS.map(([k]) => [k, p.features[k]])) : {})
  const [sim, setSim] = useState(null); const timer = useRef()
  useEffect(() => {
    if (!p) return
    clearTimeout(timer.current)
    timer.current = setTimeout(() => api(`/students/${sid}/whatif`, { method: 'POST', body: vals }).then(setSim).catch(() => {}), 250)
    return () => clearTimeout(timer.current)
  }, [vals, sid])
  if (!p) return <Callout kind="info"><b>No estimate yet.</b> Marks and attendance must be recorded before the model can produce an estimate.</Callout>
  const factors = p.factors.map((f) => ({ ...f, abs: Math.abs(f.effect) }))
  return (
    <div className="stack">
      {/Synthetic/i.test(p.data_source) && <Callout kind="warn"><b>Trained on synthetic demo data.</b> Metrics show the pipeline works, not real-world accuracy. Train on institutional data under AI model before relying on estimates.</Callout>}
      <div className="grid g-main">
        <Panel title="Estimated final marks" actions={staff && <button className="btn sm" onClick={() => api(`/students/${sid}/predictions`, { method: 'POST' }).then(() => { t.success('Prediction saved to history'); reload() }).catch((e) => t.error(e.message))}><Save size={14} />Save to history</button>}>
          <div className="row" style={{ gap: 24, alignItems: 'flex-end' }}>
            <div className="est">{p.estimate}</div><div className="muted" style={{ paddingBottom: 6 }}>out of 100<br />likely range <b>{p.low} – {p.high}</b></div>
            <div style={{ marginLeft: 'auto' }}><Badge value={p.band} /></div>
          </div>
          <div className="range" aria-hidden="true"><div className="span" style={{ left: p.low + '%', width: p.high - p.low + '%' }} /><div className="pt" style={{ left: p.estimate + '%' }} /></div>
          <div className="small muted">The range is where about 90% of holdout errors fell (typical error ±{p.typical_error} marks).</div>
          {p.reasons.length > 0 && <ul style={{ margin: '14px 0 0', paddingLeft: 18 }}>{p.reasons.map((r) => <li key={r}>{r}</li>)}</ul>}
          {p.support_probability != null && <p className="small muted mt">Classifier: chance of finishing below 50 is <b>{Math.round(p.support_probability * 100)}%</b>.</p>}
          <p className="small faint mt-s">Model {p.model} ({p.version}). Trained on: {p.data_source}</p>
        </Panel>
        <Panel title="What-if simulator">
          <div className="stack">{SLIDERS.map(([k, label, min, max, step]) => (
            <label key={k} className="field"><span className="row between"><span>{label}</span><b className="num">{fmt(vals[k])}</b></span>
              <input type="range" min={min} max={max} step={step} value={vals[k] ?? 0} onChange={(e) => setVals({ ...vals, [k]: +e.target.value })} /></label>))}
            <div className="callout info" style={{ justifyContent: 'space-between' }}><div>Simulated estimate <b style={{ fontSize: 22 }}>{sim ? sim.estimate : p.estimate}</b></div>{sim && <Badge value={sim.band} />}</div>
            <p className="small faint">Shows model behaviour only. It is not a guarantee.</p></div>
        </Panel>
      </div>
      <Panel title="Why this estimate" actions={<span className="small muted">effect in marks vs an average student (SHAP)</span>}>
        <ResponsiveContainer width="100%" height={250}>
          <BarChart data={factors} layout="vertical" margin={{ left: 40, right: 20 }}><CartesianGrid stroke={C.grid} horizontal={false} />
            <XAxis type="number" fontSize={12} /><YAxis type="category" dataKey="factor" fontSize={12} width={120} /><Tooltip formatter={(v) => [`${v > 0 ? '+' : ''}${v} marks`, 'Effect']} />
            <ReferenceLine x={0} stroke="#8A97A5" /><Bar isAnimationActive={false} dataKey="effect" radius={3}>{factors.map((f) => <Cell key={f.factor} fill={f.effect >= 0 ? '#2B7A4B' : '#B3261E'} />)}</Bar></BarChart>
        </ResponsiveContainer>
        <p className="small muted">Green factors raise the estimate, red factors lower it. This explains the model; it does not prove cause. Faculty must review consequential flags.</p>
      </Panel>
      {d.history.length > 0 && <Panel title="Saved predictions" flush><table className="tbl dense"><thead><tr><th>When</th><th className="r">Estimate</th><th>Band</th><th>Model</th></tr></thead><tbody>
        {d.history.map((h, i) => <tr key={i}><td>{h.at.replace('T', ' ')}</td><td className="r">{h.score}</td><td><Badge value={h.band} /></td><td>{h.model}</td></tr>)}</tbody></table></Panel>}
    </div>
  )
}

/* ---------------- Academics ---------------- */
function Academics({ d, sid, staff, reload }) {
  const t = useToast()
  const subs = d.subjects.map((s) => ({ value: s.code, label: `${s.code} · ${s.name}` }))
  const [sub, setSub] = useState({ topic: { subject: subs[0]?.value, topic: '', score: 50 }, submission: { subject: subs[0]?.value, title: 'Assignment 1', status: 'Submitted' }, result: { semester: d.student.semester - 1 || 1, sgpa: 7.5 } })
  const save = (kind, path, body) => api(`/students/${sid}/${path}`, { method: 'PUT', body }).then(() => { t.success('Saved'); reload() }).catch((e) => t.error(e.message))
  const up = (k, f, v) => setSub({ ...sub, [k]: { ...sub[k], [f]: v } })
  return (
    <div className="stack">
      <div className="grid g2">
        <Panel title="Topic scores" flush>{d.topics.length === 0 ? <Empty title="No topic scores recorded" /> : <table className="tbl dense"><thead><tr><th>Subject</th><th>Topic</th><th className="r">Score</th></tr></thead><tbody>
          {d.topics.map((x, i) => <tr key={i}><td>{x.subject}</td><td>{x.topic}</td><td className="r"><span style={{ color: x.score < 50 ? 'var(--high)' : undefined, fontWeight: x.score < 50 ? 600 : 400 }}>{x.score}%</span></td></tr>)}</tbody></table>}</Panel>
        <Panel title="Assignments and submissions" flush>{d.submissions.length === 0 ? <Empty title="No submissions recorded" /> : <table className="tbl dense"><thead><tr><th>Subject</th><th>Title</th><th>Status</th></tr></thead><tbody>
          {d.submissions.map((x, i) => <tr key={i}><td>{x.subject}</td><td>{x.title}</td><td><Badge value={x.status} /></td></tr>)}</tbody></table>}</Panel>
      </div>
      <Panel title="Upcoming assessments" flush>{d.upcoming.length === 0 ? <Empty title="Nothing scheduled" /> : <table className="tbl dense"><tbody>
        {d.upcoming.map((x, i) => <tr key={i}><td><b>{x.title}</b></td><td>{x.subject}</td><td className="r">{x.due}</td></tr>)}</tbody></table>}</Panel>
      {staff && subs.length > 0 && (
        <div className="grid g3">
          <Panel title="Record topic score"><div className="stack">
            <Field label="Subject"><Select value={sub.topic.subject} onChange={(v) => up('topic', 'subject', v)} options={subs} /></Field>
            <Field label="Topic"><input className="input" value={sub.topic.topic} onChange={(e) => up('topic', 'topic', e.target.value)} /></Field>
            <Field label="Score %"><input className="input" type="number" min="0" max="100" value={sub.topic.score} onChange={(e) => up('topic', 'score', +e.target.value)} /></Field>
            <button className="btn primary" disabled={!sub.topic.topic} onClick={() => save('topic', 'topics', sub.topic)}>Save topic score</button></div></Panel>
          <Panel title="Record submission"><div className="stack">
            <Field label="Subject"><Select value={sub.submission.subject} onChange={(v) => up('submission', 'subject', v)} options={subs} /></Field>
            <Field label="Title"><input className="input" value={sub.submission.title} onChange={(e) => up('submission', 'title', e.target.value)} /></Field>
            <Field label="Status"><Select value={sub.submission.status} onChange={(v) => up('submission', 'status', v)} options={['Submitted', 'Late', 'Missing']} /></Field>
            <button className="btn primary" disabled={!sub.submission.title} onClick={() => save('submission', 'submissions', sub.submission)}>Save submission</button></div></Panel>
          <Panel title="Record semester result"><div className="stack">
            <Field label="Semester"><input className="input" type="number" min="1" max="12" value={sub.result.semester} onChange={(e) => up('result', 'semester', +e.target.value)} /></Field>
            <Field label="SGPA" hint="0 – 10"><input className="input" type="number" min="0" max="10" step="0.01" value={sub.result.sgpa} onChange={(e) => up('result', 'sgpa', +e.target.value)} /></Field>
            <button className="btn primary" onClick={() => save('result', 'results', sub.result)}>Save result</button></div></Panel>
        </div>)}
    </div>
  )
}

/* ---------------- Study plan ---------------- */
function Plan({ d, sid, reload }) {
  const t = useToast()
  const [hours, setHours] = useState(d.plan?.hours || 12); const [goal, setGoal] = useState(d.plan?.goal || 'Score 75+')
  const [rows, setRows] = useState(d.plan?.plan || []); const [dirty, setDirty] = useState(false)
  const gen = () => api(`/students/${sid}/plan/generate`, { method: 'POST', body: { hours: +hours, goal } }).then((r) => { setRows(r.plan); setDirty(true); t.success('Plan generated. Edit it, then save.') }).catch((e) => t.error(e.message))
  const save = () => api(`/students/${sid}/plan`, { method: 'PUT', body: { goal, hours: +hours, plan: rows } }).then(() => { t.success('Plan saved'); setDirty(false); reload() }).catch((e) => t.error(e.message))
  const edit = (i, k, v) => { setRows(rows.map((r, j) => (j === i ? { ...r, [k]: v } : r))); setDirty(true) }
  const total = rows.reduce((a, r) => a + (+r.hours || 0), 0)
  return (
    <div className="stack">
      <Panel title="Weekly study plan" actions={<>
        <button className="btn" onClick={gen}><RefreshCw size={15} />{rows.length ? 'Regenerate' : 'Generate plan'}</button>
        <button className="btn primary" disabled={!rows.length || !dirty} onClick={save}><Save size={15} />Save plan</button></>}>
        <div className="form-grid" style={{ maxWidth: 560 }}>
          <Field label="Hours available per week"><input className="input" type="number" min="1" max="80" value={hours} onChange={(e) => setHours(e.target.value)} /></Field>
          <Field label="Goal"><input className="input" value={goal} onChange={(e) => setGoal(e.target.value)} /></Field></div>
        <p className="small muted mt-s">Hours are weighted towards weaker subjects, low-scoring topics and assessments due within 14 days. Everything below is editable.</p>
      </Panel>
      <Panel flush>{rows.length === 0 ? <Empty title="No plan yet">Generate a plan from marks, topics and upcoming assessments.</Empty> :
        <div className="tbl-wrap"><table className="tbl"><thead><tr><th>Subject</th><th>Hours / week</th><th>Focus</th><th>Revise before</th><th>Task</th></tr></thead><tbody>
          {rows.map((r, i) => <tr key={i}><td><b>{r.subject}</b></td>
            <td><input className="input num-in" type="number" min="0" step="0.5" value={r.hours} onChange={(e) => edit(i, 'hours', +e.target.value)} aria-label={`Hours for ${r.subject}`} /></td>
            <td><input className="input" value={r.focus} onChange={(e) => edit(i, 'focus', e.target.value)} /></td>
            <td><input className="input" type="date" value={r.revise_before} onChange={(e) => edit(i, 'revise_before', e.target.value)} style={{ width: 150 }} /></td>
            <td><input className="input" value={r.task} onChange={(e) => edit(i, 'task', e.target.value)} /></td></tr>)}
        </tbody></table>
          <div className="small muted" style={{ padding: '10px 16px' }}>Total {fmt(total)} h per week{d.plan && !dirty ? ` · saved ${d.plan.updated_at.replace('T', ' ')}` : ''}{dirty ? ' · unsaved changes' : ''}</div></div>}</Panel>
    </div>
  )
}

/* ---------------- Follow-ups ---------------- */
function FollowUps({ d, sid, reload }) {
  const t = useToast(); const [note, setNote] = useState(''); const [status, setStatus] = useState('Open')
  const add = () => api(`/students/${sid}/interventions`, { method: 'POST', body: { note, status } }).then(() => { setNote(''); t.success('Follow-up added'); reload() }).catch((e) => t.error(e.message))
  const patch = (id, s) => api(`/interventions/${id}`, { method: 'PATCH', body: { status: s } }).then(reload).catch((e) => t.error(e.message))
  return (
    <div className="grid g-main">
      <Panel title="History" flush>{d.interventions.length === 0 ? <Empty title="No follow-ups yet">Record remarks and actions agreed with the student.</Empty> :
        <ul className="list" style={{ padding: '0 18px' }}>{d.interventions.map((i) => (
          <li key={i.id}><div className="grow"><div>{i.note}</div><div className="small muted">{i.day} · {i.faculty}</div></div>
            <div style={{ width: 130 }}><Select value={i.status} onChange={(v) => patch(i.id, v)} options={['Open', 'In progress', 'Closed']} aria-label="Status" /></div></li>))}</ul>}</Panel>
      <Panel title="Add follow-up"><div className="stack">
        <Field label="Remark or action"><textarea className="input" rows={4} value={note} onChange={(e) => setNote(e.target.value)} /></Field>
        <Field label="Status"><Select value={status} onChange={setStatus} options={['Open', 'In progress', 'Closed']} /></Field>
        <button className="btn primary" disabled={note.trim().length < 2} onClick={add}>Add follow-up</button></div></Panel>
    </div>
  )
}

/* ---------------- Page ---------------- */
export default function StudentDetail({ sid: own }) {
  const params = useParams(); const sid = own || params.sid
  const { user } = useAuth(); const t = useToast(); const staff = user.role !== 'student'
  const s = useAsync(() => api(`/students/${sid}/dashboard`), [sid])
  const [tab, setTab] = useState('overview')
  const tabs = [{ id: 'overview', label: 'Overview' }, { id: 'prediction', label: 'AI estimate' }, { id: 'academics', label: 'Academics' }, { id: 'plan', label: 'Study plan' }, ...(staff ? [{ id: 'follow', label: 'Follow-ups' }] : [])]
  return (
    <Async state={s}>{(d) => (
      <>
        {staff && <Link to="/students" className="row small" style={{ marginBottom: 12 }}><ArrowLeft size={14} />Back to students</Link>}
        <div className="page-head">
          <div className="row" style={{ gap: 14 }}><Avatar name={d.student.name} /><div><h1>{d.student.name}</h1>
            <div className="muted">{d.student.id} · {d.student.dept} · Semester {d.student.semester} · Previous CGPA {fmt(d.student.prev_cgpa, 2)} · {d.student.backlogs} backlog(s)</div></div></div>
          <div className="row"><Badge value={d.prediction?.band} />
            <button className="btn" onClick={() => download(`/reports/student/${sid}.pdf`, `${sid}_report.pdf`).catch((e) => t.error(e.message))}><Download size={16} />Download report</button></div>
        </div>
        {d.incomplete && <div style={{ marginBottom: 16 }}><Callout kind="info">Marks or attendance are missing for this student, so no estimate can be shown yet.</Callout></div>}
        <Tabs tabs={tabs} value={tab} onChange={setTab} />
        {tab === 'overview' && <Overview d={d} />}
        {tab === 'prediction' && <Prediction d={d} sid={sid} staff={staff} reload={s.reload} />}
        {tab === 'academics' && <Academics d={d} sid={sid} staff={staff} reload={s.reload} />}
        {tab === 'plan' && <Plan key={d.plan?.updated_at || 'new'} d={d} sid={sid} reload={s.reload} />}
        {tab === 'follow' && staff && <FollowUps d={d} sid={sid} reload={s.reload} />}
      </>)}
    </Async>
  )
}
