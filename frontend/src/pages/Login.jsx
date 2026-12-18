import { useState } from 'react'
import { BellRing, BrainCircuit, FileCheck2 } from 'lucide-react'
import { useAuth } from '../auth'
import { Callout, Field } from '../components/ui'
import { Logo } from '../components/Layout'

const DEMO = [['Admin', 'admin', 'Admin@123'], ['Faculty', 'faculty', 'Faculty@123'], ['Student', 'S001', 'Student@123']]

function Contours() {
  // Topographic contour lines: the TREKVERSE motif
  const rings = Array.from({ length: 16 }, (_, i) => i)
  return (
    <svg className="contours" viewBox="0 0 800 900" preserveAspectRatio="xMidYMid slice" aria-hidden="true">
      {rings.map((i) => (
        <path key={i} fill="none" stroke="#2DB5A8" strokeOpacity={0.08 + i * 0.012} strokeWidth="1.2"
          d={`M${-60 + i * 22} ${760 - i * 14} C ${120 + i * 18} ${560 - i * 20}, ${260 + i * 10} ${640 - i * 24}, ${400 + i * 6} ${480 - i * 22} S ${640 - i * 8} ${300 - i * 10}, ${880 - i * 12} ${180 + i * 6}`} />
      ))}
      {rings.map((i) => (
        <ellipse key={'e' + i} cx="600" cy="250" rx={30 + i * 20} ry={18 + i * 12} fill="none" stroke="#5FD0C4" strokeOpacity={0.05 + (16 - i) * 0.008} />
      ))}
    </svg>
  )
}

export default function Login() {
  const { login } = useAuth()
  const [u, setU] = useState(''); const [p, setP] = useState(''); const [err, setErr] = useState(''); const [busy, setBusy] = useState(false)
  const submit = async (e) => {
    e.preventDefault(); setErr(''); setBusy(true)
    try { await login(u.trim(), p) } catch (x) { setErr(x.message) } finally { setBusy(false) }
  }
  return (
    <div className="login">
      <div className="login-art">
        <Contours />
        <div className="row"><Logo size={36} /><b style={{ fontSize: 18 }}>TREKVERSE</b></div>
        <div>
          <h1>See who needs support before the exam does.</h1>
          <p>One campus platform for attendance, marks and early-warning insight. Every prediction is explained and stays under faculty review.</p>
        </div>
        <ul>
          <li><BrainCircuit size={18} />Explainable performance estimates</li>
          <li><BellRing size={18} />Attendance and assessment alerts</li>
          <li><FileCheck2 size={18} />Validated imports and one-click PDF reports</li>
        </ul>
      </div>
      <div className="login-form">
        <form className="login-card stack" onSubmit={submit}>
          <div><h1>Sign in</h1><p className="muted mt-s">Use your campus account.</p></div>
          {err && <Callout kind="bad">{err}</Callout>}
          <Field label="Username"><input className="input" value={u} onChange={(e) => setU(e.target.value)} autoFocus autoComplete="username" required /></Field>
          <Field label="Password"><input className="input" type="password" value={p} onChange={(e) => setP(e.target.value)} autoComplete="current-password" required /></Field>
          <button className="btn primary" disabled={busy}>{busy ? 'Signing in…' : 'Sign in'}</button>
          <div>
            <div className="small muted">Demo accounts (fill the form):</div>
            <div className="demo">{DEMO.map(([l, a, b]) => <button type="button" key={a} onClick={() => { setU(a); setP(b) }}>{l}</button>)}</div>
            <p className="small faint mt-s">Demo data is synthetic. Change these passwords before real use.</p>
          </div>
        </form>
      </div>
    </div>
  )
}
