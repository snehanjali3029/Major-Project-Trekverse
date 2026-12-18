import { useState } from 'react'
import { FileSpreadsheet, FileText } from 'lucide-react'
import { api, download } from '../api'
import { Async, Avatar, PageHead, Panel, useAsync, useToast } from '../components/ui'

export default function Reports() {
  const t = useToast(); const [q, setQ] = useState('')
  const s = useAsync(() => Promise.all([api('/reports/summary'), api('/students')]).then(([sum, students]) => ({ sum, students })), [])
  const dl = (p, f) => download(p, f).then(() => t.success('Download started')).catch((e) => t.error(e.message))
  return (
    <>
      <PageHead title="Reports and exports" sub="Downloads include only the students and subjects you are authorised to see. Exports are recorded in the audit log." />
      <Async state={s}>{({ sum, students }) => (
        <div className="stack">
          <div className="grid g3">
            {[['Department summary', 'Averages and support needs by department', [['PDF', '/reports/department.pdf', 'department_report.pdf', FileText], ['CSV', '/reports/department.csv', 'department_report.csv', FileSpreadsheet]]],
              ['Marks', 'Internal, quiz and assignment marks per subject', [['CSV', '/reports/marks.csv', 'marks.csv', FileSpreadsheet]]],
              ['Attendance', 'Classes held, attended and percentage per student', [['CSV', '/reports/attendance.csv', 'attendance_summary.csv', FileSpreadsheet]]]].map(([title, sub, btns]) => (
              <Panel key={title} title={title}><p className="muted small" style={{ minHeight: 40 }}>{sub}</p><div className="row mt-s">{btns.map(([l, p, f, I]) => <button key={l} className="btn" onClick={() => dl(p, f)}><I size={16} />{l}</button>)}</div></Panel>))}
          </div>
          <Panel title="Department summary" flush><table className="tbl"><thead><tr><th>Department</th><th className="r">Students</th><th className="r">Avg attendance</th><th className="r">Avg estimate</th><th className="r">High support need</th></tr></thead><tbody>
            {sum.map((r) => <tr key={r.dept}><td><b>{r.dept}</b></td><td className="r">{r.students}</td><td className="r">{r.attendance}%</td><td className="r">{r.estimate}</td><td className="r">{r.high}</td></tr>)}</tbody></table></Panel>
          <Panel title="Student reports" flush actions={<input className="input" style={{ width: 220 }} placeholder="Search students" value={q} onChange={(e) => setQ(e.target.value)} aria-label="Search students" />}>
            <div style={{ maxHeight: 420, overflow: 'auto' }}><table className="tbl dense"><tbody>
              {students.filter((x) => !q || (x.name + x.id).toLowerCase().includes(q.toLowerCase())).map((x) => (
                <tr key={x.id}><td><div className="row"><Avatar small name={x.name} /><div><b>{x.name}</b><div className="small muted">{x.id} · {x.dept}</div></div></div></td>
                  <td className="r"><button className="btn sm" onClick={() => dl(`/reports/student/${x.id}.pdf`, `${x.id}_report.pdf`)}><FileText size={14} />PDF report</button></td></tr>))}</tbody></table></div></Panel>
        </div>)}
      </Async>
    </>
  )
}
