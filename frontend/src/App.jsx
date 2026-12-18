import { Navigate, Route, Routes } from 'react-router-dom'
import { useAuth } from './auth'
import Layout from './components/Layout'
import { Loading } from './components/ui'
import Login from './pages/Login'
import Dashboard from './pages/Dashboard'
import Students from './pages/Students'
import StudentDetail from './pages/StudentDetail'
import Attendance from './pages/Attendance'
import Marks from './pages/Marks'
import ImportCenter from './pages/ImportCenter'
import Analytics from './pages/Analytics'
import Reports from './pages/Reports'
import Admin from './pages/Admin'
import ModelPage from './pages/ModelPage'
import Account from './pages/Account'

const Guard = ({ roles, children }) => {
  const { user } = useAuth()
  return roles.includes(user.role) ? children : <Navigate to="/" replace />
}
const staff = ['admin', 'faculty']

export default function App() {
  const { user, ready } = useAuth()
  if (!ready) return <Loading label="Starting" />
  if (!user) return <Routes><Route path="*" element={<Login />} /></Routes>
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route index element={user.role === 'student' ? <StudentDetail sid={user.username} /> : <Dashboard />} />
        <Route path="students" element={<Guard roles={staff}><Students /></Guard>} />
        <Route path="students/:sid" element={<Guard roles={staff}><StudentDetail /></Guard>} />
        <Route path="attendance" element={<Guard roles={staff}><Attendance /></Guard>} />
        <Route path="marks" element={<Guard roles={staff}><Marks /></Guard>} />
        <Route path="import" element={<Guard roles={staff}><ImportCenter /></Guard>} />
        <Route path="analytics" element={<Guard roles={staff}><Analytics /></Guard>} />
        <Route path="reports" element={<Guard roles={staff}><Reports /></Guard>} />
        <Route path="model" element={<Guard roles={staff}><ModelPage /></Guard>} />
        <Route path="admin" element={<Guard roles={['admin']}><Admin /></Guard>} />
        <Route path="account" element={<Account />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Route>
    </Routes>
  )
}
