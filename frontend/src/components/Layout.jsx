import { useState } from 'react'
import { NavLink, Outlet, Link } from 'react-router-dom'
import { BarChart3, Brain, CalendarCheck, ClipboardList, FileText, LayoutDashboard, LogOut, Menu, Mountain, Settings, ShieldAlert, Upload, UserCircle, Users } from 'lucide-react'
import { useAuth } from '../auth'
import { Avatar } from './ui'

const NAV = {
  admin: [['/', 'Overview', LayoutDashboard], ['/students', 'Students', Users], ['/attendance', 'Attendance', CalendarCheck], ['/marks', 'Marks', ClipboardList],
    ['/import', 'Import data', Upload], ['/analytics', 'Analytics', BarChart3], ['/reports', 'Reports', FileText], ['/model', 'AI model', Brain], ['/admin', 'Administration', Settings]],
  faculty: [['/', 'Overview', LayoutDashboard], ['/students', 'My students', Users], ['/attendance', 'Attendance', CalendarCheck], ['/marks', 'Marks', ClipboardList],
    ['/import', 'Import data', Upload], ['/analytics', 'Analytics', BarChart3], ['/reports', 'Reports', FileText], ['/model', 'AI model', Brain]],
  student: [['/', 'My dashboard', LayoutDashboard]],
}

export const Logo = ({ size = 30 }) => (
  <svg width={size} height={size} viewBox="0 0 32 32" aria-hidden="true"><rect width="32" height="32" rx="8" fill="#18334F" /><path d="M5 24l8-13 5 8 3-4 6 9z" fill="#2DB5A8" /><circle cx="23" cy="9" r="2.2" fill="#fff" opacity=".85" /></svg>
)

export default function Layout() {
  const { user, logout } = useAuth()
  const [open, setOpen] = useState(false)
  const items = NAV[user.role]
  return (
    <div className="shell">
      {open && <div className="scrim" onClick={() => setOpen(false)} />}
      <aside className={'side' + (open ? ' open' : '')}>
        <div className="brand"><Logo /><div>TREKVERSE<small>Smart Campus Intelligence</small></div></div>
        <nav className="nav" onClick={() => setOpen(false)}>
          {items.map(([to, label, I]) => <NavLink key={to} to={to} end={to === '/'}><I size={18} />{label}</NavLink>)}
          <div className="sep" />
          <NavLink to="/account"><UserCircle size={18} />Account</NavLink>
        </nav>
        <div className="me"><Avatar small name={user.full_name} /><div className="who"><b>{user.full_name}</b><span>{user.role}</span></div>
          <button onClick={logout} title="Sign out" aria-label="Sign out"><LogOut size={18} /></button></div>
      </aside>
      <div className="main">
        <div className="topbar"><button onClick={() => setOpen(true)} aria-label="Open menu"><Menu size={22} /></button><Mountain size={18} />TREKVERSE</div>
        {user.must_change_password && <div className="banner"><ShieldAlert size={18} />You are using a temporary password. <Link to="/account">Change it now</Link></div>}
        <main className="content"><Outlet /></main>
      </div>
    </div>
  )
}
