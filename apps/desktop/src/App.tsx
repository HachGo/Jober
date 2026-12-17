import { Navigate, Route, Routes, useLocation } from 'react-router'
import { AppShell } from './components/AppShell'
import { useSession } from './lib/session'
import { Login } from './pages/Login'
import { Jobs } from './pages/Jobs'
import { Memory } from './pages/Memory'
import { Resume, Sources } from './pages/Placeholders'
import { Settings } from './pages/Settings'
import { Today } from './pages/Today'
import { Tracker } from './pages/Tracker'

function RequireAuth({ children }: { children: React.ReactNode }) {
  const loggedIn = useSession((s) => !!s.refreshToken)
  const location = useLocation()
  if (!loggedIn) return <Navigate to="/login" replace state={{ from: location }} />
  return children
}

export default function App() {
  const loggedIn = useSession((s) => !!s.refreshToken)
  return (
    <Routes>
      <Route path="/login" element={loggedIn ? <Navigate to="/today" replace /> : <Login />} />
      <Route
        element={
          <RequireAuth>
            <AppShell />
          </RequireAuth>
        }
      >
        <Route path="/today" element={<Today />} />
        <Route path="/jobs" element={<Jobs />} />
        <Route path="/tracker" element={<Tracker />} />
        <Route path="/resume" element={<Resume />} />
        <Route path="/memory" element={<Memory />} />
        <Route path="/sources" element={<Sources />} />
        <Route path="/settings" element={<Settings />} />
      </Route>
      <Route path="*" element={<Navigate to="/today" replace />} />
    </Routes>
  )
}
