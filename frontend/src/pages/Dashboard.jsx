import { Link, useNavigate } from 'react-router-dom'
import { CartesianGrid, Cell, Legend, Line, LineChart, Pie, PieChart, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis, Bar, BarChart } from 'recharts'
import { CalendarCheck, ClipboardList, Upload } from 'lucide-react'
import { api } from '../api'
import { useAuth } from '../auth'
import { Async, Avatar, Badge, Empty, Kpis, PageHead, Panel, bandColor, fmt, useAsync } from '../components/ui'

export const C = { teal: '#0B7A75', glow: '#2DB5A8', ink: '#25476B', amber: '#C98A0A', grid: '#E6EBF0', violet: '#7B61C9' }

export default function Dashboard() {
  const { user } = useAuth(); const nav = useNavigate()
  const s = useAsync(() => Promise.all([api('/analytics/overview'), api('/alerts')]).then(([o, a]) => ({ o, a })), [])
  return (
    <>
      <PageHead title={`Welcome back, ${user.full_name.split(' ').slice(-1)[0]}`} sub={user.role === 'admin' ? 'Campus-wide view across all departments.' : 'Your classes at a glance.'}>
        <Link className="btn" to="/attendance"><CalendarCheck size={16} />Take attendance</Link>
        <Link className="btn" to="/marks"><ClipboardList size={16} />Enter marks</Link>
        <Link className="btn primary" to="/import"><Upload size={16} />Import data</Link>
      </PageHead>
      <Async state={s}>{({ o, a }) => {
        const k = o.kpis
        if (!k.students) return <Panel><Empty title="No students in your classes yet">Ask an administrator to assign you to a subject, or import students.</Empty></Panel>
        const risk = Object.entries(o.risk).map(([name, value]) => ({ name, value }))
        const subj = o.subjects.map((x) => ({ name: x.code, Internal: x.internal, Quiz: x.quiz, Assignment: x.assignment }))
        return (
          <div className="stack">
            <Kpis items={[
              { label: 'Students', value: k.students, sub: `${k.subjects} subjects` },
              { label: 'Average attendance', value: k.avg_attendance != null ? k.avg_attendance + '%' : null, sub: `threshold ${o.threshold}%` },
              { label: 'Average estimated final', value: k.avg_estimate, sub: 'out of 100 (model estimate)' },
              { label: 'High support need', value: k.high, sub: 'for faculty review', warn: k.high > 0 },
              { label: 'Below attendance threshold', value: k.low_attendance, sub: 'students', warn: k.low_attendance > 0 },
            ]} />
            <div className="grid g-main">
              <Panel title="Attendance trend" actions={<span className="small muted">class average by month</span>}>
                <ResponsiveContainer width="100%" height={250}>
                  <LineChart data={o.attendance_trend} margin={{ left: -14, right: 10 }}>
                    <CartesianGrid stroke={C.grid} vertical={false} /><XAxis dataKey="month" fontSize={12} /><YAxis domain={[40, 100]} fontSize={12} unit="%" />
                    <Tooltip /><ReferenceLine y={o.threshold} stroke="#B3261E" strokeDasharray="4 4" label={{ value: 'threshold', fill: '#B3261E', fontSize: 11, position: 'insideTopRight' }} />
                    <Line isAnimationActive={false} type="monotone" dataKey="pct" name="Attendance %" stroke={C.teal} strokeWidth={2.5} dot={{ r: 4 }} />
                  </LineChart>
                </ResponsiveContainer>
              </Panel>
              <Panel title="Support bands">
                <ResponsiveContainer width="100%" height={200}>
                  <PieChart><Pie isAnimationActive={false} data={risk} dataKey="value" nameKey="name" innerRadius={55} outerRadius={85} paddingAngle={2}>
                    {risk.map((r) => <Cell key={r.name} fill={bandColor[r.name]} />)}</Pie><Tooltip /></PieChart>
                </ResponsiveContainer>
                <div className="legend" style={{ justifyContent: 'center' }}>{risk.map((r) => <span key={r.name}><i style={{ background: bandColor[r.name] }} />{r.name}: <b>{r.value}</b></span>)}</div>
              </Panel>
            </div>
            <div className="grid g-main">
              <Panel title="Students to review first" flush actions={<Link to="/students" className="small">All students</Link>}>
                <div className="tbl-wrap"><table className="tbl"><thead><tr><th>Student</th><th className="r">Attendance</th><th className="r">Estimate</th><th>Band</th></tr></thead><tbody>
                  {o.attention.map((r) => (
                    <tr key={r.id} className="click" onClick={() => nav('/students/' + r.id)}>
                      <td><div className="row"><Avatar small name={r.name} /><div><b>{r.name}</b><div className="small muted">{r.id} · {r.dept}</div></div></div></td>
                      <td className="r">{fmt(r.attendance)}%</td><td className="r">{fmt(r.estimate)}</td><td><Badge value={r.band} /></td></tr>
                  ))}</tbody></table></div>
              </Panel>
              <Panel title="Open alerts" flush>
                {a.length === 0 ? <Empty title="No alerts">Attendance and marks are within thresholds.</Empty> :
                  <ul className="list" style={{ padding: '0 18px', maxHeight: 360, overflow: 'auto' }}>{a.slice(0, 12).map((x, i) => (
                    <li key={i}><Badge value={x.severity === 'info' ? 'info' : x.severity} label={x.type} />
                      <div><Link to={'/students/' + x.student_id}><b>{x.name}</b></Link><div className="small muted">{x.message}</div></div></li>))}</ul>}
              </Panel>
            </div>
            <Panel title="Subject performance" actions={<span className="small muted">class averages, % of maximum</span>}>
              <ResponsiveContainer width="100%" height={260}>
                <BarChart data={subj} margin={{ left: -14 }}><CartesianGrid stroke={C.grid} vertical={false} /><XAxis dataKey="name" fontSize={12} /><YAxis domain={[0, 100]} fontSize={12} /><Tooltip /><Legend />
                  <Bar isAnimationActive={false} dataKey="Internal" fill={C.ink} radius={[3, 3, 0, 0]} /><Bar isAnimationActive={false} dataKey="Quiz" fill={C.glow} radius={[3, 3, 0, 0]} /><Bar isAnimationActive={false} dataKey="Assignment" fill={C.amber} radius={[3, 3, 0, 0]} /></BarChart>
              </ResponsiveContainer>
            </Panel>
          </div>
        )
      }}</Async>
    </>
  )
}
