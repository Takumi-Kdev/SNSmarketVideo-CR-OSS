import { Routes, Route, Link, useLocation } from 'react-router-dom'
import Dashboard from './pages/Dashboard'
import WorkspaceCreate from './pages/WorkspaceCreate'
import WorkspaceDetail from './pages/WorkspaceDetail'
import SetupWizard from './pages/SetupWizard'
import Help from './pages/Help'
import PostsDashboard from './pages/PostsDashboard'
import SettingsPage from './pages/SettingsPage'

const navItems = [
  { path: '/', label: 'ダッシュボード', icon: '◫' },
  { path: '/posts', label: '投稿状況', icon: '📊' },
  { path: '/settings', label: '設定', icon: '⚙' },
  { path: '/workspace/new', label: '新規作成', icon: '+' },
  { path: '/setup', label: 'セットアップ', icon: '🔧' },
  { path: '/help', label: 'ヘルプ', icon: '?' },
]

export default function App() {
  const location = useLocation()

  return (
    <div className="flex h-screen overflow-hidden">
      <nav className="w-56 bg-slate-800 border-r border-slate-700 flex flex-col flex-shrink-0 hidden md:flex">
        <div className="p-4 border-b border-slate-700">
          <h1 className="text-lg font-bold text-white tracking-tight">Short Video Maker</h1>
          <p className="text-xs text-slate-400 mt-1">v1.7.0</p>
        </div>
        <div className="flex-1 py-4">
          {navItems.map((item) => (
            <Link
              key={item.path}
              to={item.path}
              className={`flex items-center gap-3 px-4 py-2.5 mx-2 rounded-lg text-sm transition-colors ${
                location.pathname === item.path
                  ? 'bg-indigo-600 text-white'
                  : 'text-slate-300 hover:bg-slate-700'
              }`}
            >
              <span className="text-lg">{item.icon}</span>
              {item.label}
            </Link>
          ))}
        </div>
        <div className="p-4 border-t border-slate-700">
          <p className="text-xs text-slate-500">SNSマーケティング動画創作</p>
        </div>
      </nav>

      <nav className="md:hidden fixed bottom-0 inset-x-0 bg-slate-800 border-t border-slate-700 z-50">
        <div className="flex justify-around">
          {navItems.map((item) => (
            <Link
              key={item.path}
              to={item.path}
              className={`flex flex-col items-center py-2 px-3 text-xs ${
                location.pathname === item.path
                  ? 'text-indigo-400'
                  : 'text-slate-400'
              }`}
            >
              <span className="text-xl">{item.icon}</span>
              {item.label}
            </Link>
          ))}
        </div>
      </nav>

      <main className="flex-1 overflow-y-auto pb-16 md:pb-0">
        <Routes>
          <Route path="/" element={<Dashboard />} />
          <Route path="/posts" element={<PostsDashboard />} />
          <Route path="/settings" element={<SettingsPage />} />
          <Route path="/workspace/new" element={<WorkspaceCreate />} />
          <Route path="/workspace/:id" element={<WorkspaceDetail />} />
          <Route path="/setup" element={<SetupWizard />} />
          <Route path="/help" element={<Help />} />
        </Routes>
      </main>
    </div>
  )
}
