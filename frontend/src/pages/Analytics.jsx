import { Bar, BarChart, CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { api } from '../api'
import { Async, Empty, PageHead, Panel, useAsync } from '../components/ui'
import { C } from './Dashboard'

const Chart = ({ children, h = 260 }) => <ResponsiveContainer width="100%" height={h}>{children}</ResponsiveContainer>
const axes = (x) => <><CartesianGrid stroke={C.grid} vertical={false} /><XAxis dataKey={x} fontSize={12} /><YAxis fontSize={12} allowDecimals={false} /><Tooltip /></>

export default function Analytics() {
  const s = useAsync(() => api('/analytics/overview'), [])
  return (
    <>
      <PageHead title="Analytics" sub="All figures are calculated from stored records for the students you are allowed to see." />
      <Async state={s}>{(o) => !o.kpis.scored ? <Panel><Empty title="Not enough data yet">Record marks and attendance to see analytics.</Empty></Panel> : (
        <div className="grid g2">
          <Panel title="Attendance distribution"><Chart><BarChart data={o.attendance_buckets}>{axes('range')}<Bar isAnimationActive={false} dataKey="students" name="Students" fill={C.teal} radius={[4, 4, 0, 0]} /></BarChart></Chart></Panel>
          <Panel title="Estimated final marks"><Chart><BarChart data={o.estimate_histogram}>{axes('range')}<Bar isAnimationActive={false} dataKey="students" name="Students" fill={C.ink} radius={[4, 4, 0, 0]} /></BarChart></Chart></Panel>
          <Panel title="Subject comparison" actions={<span className="small muted">% of maximum</span>}><Chart>
            <BarChart data={o.subjects}>{axes('code')}<Legend /><Bar isAnimationActive={false} dataKey="internal" name="Internal" fill={C.ink} radius={[3, 3, 0, 0]} /><Bar isAnimationActive={false} dataKey="quiz" name="Quiz" fill={C.glow} radius={[3, 3, 0, 0]} /><Bar isAnimationActive={false} dataKey="assignment" name="Assignment" fill={C.amber} radius={[3, 3, 0, 0]} /><Bar isAnimationActive={false} dataKey="attendance" name="Attendance" fill={C.violet} radius={[3, 3, 0, 0]} /></BarChart></Chart></Panel>
          <Panel title="Support band by department"><Chart>
            <BarChart data={o.departments}>{axes('dept')}<Legend /><Bar isAnimationActive={false} dataKey="Low" stackId="a" fill="#2B7A4B" /><Bar isAnimationActive={false} dataKey="Moderate" stackId="a" fill="#C98A0A" /><Bar isAnimationActive={false} dataKey="High" stackId="a" fill="#B3261E" /></BarChart></Chart></Panel>
          <Panel title="Attendance trend"><Chart><LineChart data={o.attendance_trend}>{axes('month')}<Line isAnimationActive={false} dataKey="pct" name="Attendance %" stroke={C.teal} strokeWidth={2.5} dot={{ r: 4 }} /></LineChart></Chart></Panel>
          <Panel title="Semester progress" actions={<span className="small muted">average SGPA</span>}>
            {o.semester_progress.length ? <Chart><LineChart data={o.semester_progress}>{axes('semester')}<Line isAnimationActive={false} dataKey="sgpa" name="Avg SGPA" stroke={C.ink} strokeWidth={2.5} dot={{ r: 4 }} /></LineChart></Chart> : <Empty title="No semester results recorded" />}</Panel>
        </div>)}
      </Async>
    </>
  )
}
