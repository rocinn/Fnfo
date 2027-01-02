import { Routes, Route, Navigate, useLocation } from 'react-router'
import Home from './pages/Home'
import Flash from './pages/Flash'

export default function App() {
  const location = useLocation()
  // 纯静态托管未配 SPA rewrite 时，可通过 /#/flash 直达刷机页
  if (location.pathname === '/' && (location.hash === '#/flash' || location.hash === '#flash')) {
    return <Flash />
  }
  return (
    <Routes>
      <Route path="/" element={<Home />} />
      <Route path="/flash" element={<Flash />} />
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  )
}
