import { useState } from 'react'
import { api } from '../api'
import { useAuth } from '../auth'
import { Callout, Field, PageHead, Panel, useToast } from '../components/ui'

export default function Account() {
  const { user, refresh } = useAuth(); const t = useToast()
  const [p, setP] = useState({ full_name: user.full_name, email: user.email || '' })
  const [pw, setPw] = useState({ current: '', next: '', again: '' })
  const mismatch = pw.again && pw.next !== pw.again
  return (
    <>
      <PageHead title="Account" sub={`Signed in as ${user.username} (${user.role}).`} />
      <div className="grid g2" style={{ alignItems: 'start' }}>
        <Panel title="Profile"><div className="stack">
          <Field label="Full name"><input className="input" value={p.full_name} onChange={(e) => setP({ ...p, full_name: e.target.value })} /></Field>
          <Field label="Email"><input className="input" type="email" value={p.email} onChange={(e) => setP({ ...p, email: e.target.value })} /></Field>
          <div><button className="btn primary" onClick={() => api('/auth/profile', { method: 'PUT', body: p }).then(() => { t.success('Profile saved'); refresh() }).catch((e) => t.error(e.message))}>Save profile</button></div></div></Panel>
        <Panel title="Change password"><div className="stack">
          {user.must_change_password && <Callout kind="warn">You are using a temporary password. Choose a new one.</Callout>}
          <Field label="Current password"><input className="input" type="password" autoComplete="current-password" value={pw.current} onChange={(e) => setPw({ ...pw, current: e.target.value })} /></Field>
          <Field label="New password" hint="At least 8 characters, mixing letters and numbers"><input className="input" type="password" autoComplete="new-password" value={pw.next} onChange={(e) => setPw({ ...pw, next: e.target.value })} /></Field>
          <Field label="Repeat new password"><input className={'input' + (mismatch ? ' bad' : '')} type="password" autoComplete="new-password" value={pw.again} onChange={(e) => setPw({ ...pw, again: e.target.value })} /></Field>
          <div><button className="btn primary" disabled={!pw.current || !pw.next || pw.next !== pw.again}
            onClick={() => api('/auth/change-password', { method: 'POST', body: { current: pw.current, new: pw.next } }).then(() => { t.success('Password changed'); setPw({ current: '', next: '', again: '' }); refresh() }).catch((e) => t.error(e.message))}>Change password</button></div></div></Panel>
      </div>
    </>
  )
}
