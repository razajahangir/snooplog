import { useEffect, useState } from 'react'
import { NotFound } from './components/NotFound'
import { BrowserRouter, Route, Routes } from 'react-router-dom'
import { MotionConfig } from 'motion/react'
import { Layout } from './components/Layout'
import { Loader } from './components/Loader'
import { BoardsHome } from './features/board/BoardsHome'
import { BoardPage } from './features/board/BoardPage'
import { ReportPage } from './features/board/ReportPage'
import { PlanPage } from './features/plan/PlanPage'
import { BoardSettingsPage } from './features/settings/BoardSettingsPage'
import { SettingsPage } from './features/settings/SettingsPage'
import { TrailPage } from './features/trail/TrailPage'
import { SignIn } from './features/auth/SignIn'
import { PrivacyPage } from './features/account/PrivacyPage'
import { useApp } from './store/app'

function Boot() {
  const hydrate = useApp((s) => s.hydrate)
  const ready = useApp((s) => s.ready)
  const user = useApp((s) => s.user)
  const [failed, setFailed] = useState(false)
  useEffect(() => {
    hydrate().catch(() => setFailed(true))
  }, [hydrate])
  if (failed)
    return (
      <main className="grid min-h-dvh place-items-center bg-canvas px-4 text-center">
        <div>
          <h1 className="page-title text-[22px]">Can't reach the server</h1>
          <p className="mt-1.5 text-[13px] text-muted">Start it with the steps in server/README.md, then reload.</p>
          <button
            type="button"
            onClick={() => window.location.reload()}
            className="mt-4 rounded-full border border-line bg-surface px-4 py-2 text-[13px] font-medium hover:bg-hover"
          >
            Reload
          </button>
        </div>
      </main>
    )
  if (!ready) return <Loader />
  if (!user) return <SignIn />
  return (
    <Routes>
      <Route path="/" element={<Layout />}>
        <Route index element={<BoardsHome />} />
        <Route path="b/:boardId" element={<BoardPage />} />
        <Route path="b/:boardId/trail" element={<TrailPage />} />
        <Route path="b/:boardId/plan" element={<PlanPage />} />
        <Route path="b/:boardId/settings" element={<SettingsPage />} />
        <Route path="b/:boardId/board" element={<BoardSettingsPage />} />
        <Route path="b/:boardId/report" element={<ReportPage />} />
        <Route path="*" element={<NotFound />} />
      </Route>
    </Routes>
  )
}

export default function App() {
  return (
    <MotionConfig reducedMotion="user">
      <BrowserRouter>
        <Routes>
          {/* Public: it must open without signing in, and while the server is down. */}
          <Route path="/privacy" element={<PrivacyPage />} />
          <Route path="*" element={<Boot />} />
        </Routes>
      </BrowserRouter>
    </MotionConfig>
  )
}
