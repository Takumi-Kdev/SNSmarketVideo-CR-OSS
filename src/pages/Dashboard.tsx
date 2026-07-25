import { useState, useEffect } from 'react'
import { Link } from 'react-router-dom'
import type { Workspace, ResourceStatus } from '../types'
import { apiGet } from '../api'

export default function Dashboard() {
  const [workspaces, setWorkspaces] = useState<Workspace[]>([])
  const [resources, setResources] = useState<ResourceStatus>({
    cpu_percent: 0,
    gpu_percent: 0,
    memory_percent: 0,
    memory_used_gb: 0,
    memory_total_gb: 32,
    electricity_cost_yen: 0,
  })
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    loadData()
    const interval = setInterval(loadData, 5000)
    return () => clearInterval(interval)
  }, [])

  async function loadData() {
    try {
      const [ws, res] = await Promise.all([
        apiGet<Workspace[]>('/api/workspaces'),
        apiGet<ResourceStatus>('/api/resources'),
      ])
      setWorkspaces(ws)
      setResources(res)
    } catch {
      // API not available yet
    }
    setLoading(false)
  }

  const modeLabel = (mode: string) =>
    mode === 'short' ? 'ショート' : mode === 'horizontal' ? '横動画' : '編集'

  return (
    <div className="p-4 md:p-6 max-w-6xl mx-auto">
      <div className="flex items-center justify-between mb-6">
        <h2 className="text-2xl font-bold text-white">ダッシュボード</h2>
        <Link
          to="/workspace/new"
          className="bg-indigo-600 hover:bg-indigo-500 text-white px-4 py-2 rounded-lg text-sm font-medium transition-colors"
        >
          + 新規ワークスペース
        </Link>
      </div>

      <div className="grid grid-cols-2 md:grid-cols-4 gap-3 mb-6">
        <ResourceCard label="CPU" value={`${resources.cpu_percent}%`} color="blue" />
        <ResourceCard label="GPU" value={`${resources.gpu_percent}%`} color="green" />
        <ResourceCard
          label="メモリ"
          value={`${resources.memory_used_gb}/${resources.memory_total_gb} GB`}
          color="purple"
        />
        <ResourceCard label="推定電気代" value={`¥${resources.electricity_cost_yen}/h`} color="amber" />
      </div>

      <div className="mb-4">
        <h3 className="text-lg font-semibold text-white mb-3">ワークスペース一覧</h3>
      </div>

      {loading ? (
        <div className="text-center py-16">
          <p className="text-slate-400">読み込み中...</p>
        </div>
      ) : workspaces.length === 0 ? (
        <div className="text-center py-16 bg-slate-800/50 rounded-xl border border-dashed border-slate-600">
          <p className="text-slate-400 text-lg mb-4">ワークスペースがまだありません</p>
          <Link
            to="/workspace/new"
            className="inline-block bg-indigo-600 hover:bg-indigo-500 text-white px-6 py-3 rounded-lg font-medium transition-colors"
          >
            最初のワークスペースを作成
          </Link>
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {workspaces.map((ws) => (
            <WorkspaceCard key={ws.id} workspace={ws} modeLabel={modeLabel} />
          ))}
        </div>
      )}

      <p className="text-xs text-slate-600 text-center mt-8">
        バックエンド: {API_BASE || 'http://localhost:8899'}
      </p>
    </div>
  )
}

const API_BASE = window.location.origin

function ResourceCard({ label, value, color }: { label: string; value: string; color: string }) {
  const colorMap: Record<string, string> = {
    blue: 'from-blue-500/20 to-blue-600/20 border-blue-500/30',
    green: 'from-green-500/20 to-green-600/20 border-green-500/30',
    purple: 'from-purple-500/20 to-purple-600/20 border-purple-500/30',
    amber: 'from-amber-500/20 to-amber-600/20 border-amber-500/30',
  }

  return (
    <div className={`bg-gradient-to-br ${colorMap[color]} border rounded-xl p-4`}>
      <p className="text-xs text-slate-400 mb-1">{label}</p>
      <p className="text-xl font-bold text-white">{value}</p>
    </div>
  )
}

function WorkspaceCard({ workspace, modeLabel }: { workspace: Workspace; modeLabel: (m: string) => string }) {
  return (
    <Link
      to={`/workspace/${workspace.id}`}
      className="block bg-slate-800 rounded-xl border border-slate-700 hover:border-indigo-500 transition-colors p-4"
    >
      <div className="aspect-video bg-slate-700 rounded-lg mb-3 flex items-center justify-center overflow-hidden">
        {workspace.thumbnail ? (
          <img src={workspace.thumbnail} alt="" className="w-full h-full object-cover" />
        ) : (
          <span className="text-3xl text-slate-600">🎬</span>
        )}
      </div>
      <div className="flex items-center justify-between">
        <div>
          <h4 className="font-semibold text-white text-sm">{workspace.name}</h4>
          <p className="text-xs text-slate-400 mt-0.5">
            {modeLabel(workspace.mode)} · {new Date(workspace.updated_at).toLocaleDateString()}
          </p>
        </div>
        {workspace.has_running_task && (
          <span className="inline-block w-2.5 h-2.5 bg-green-400 rounded-full animate-pulse" />
        )}
      </div>
    </Link>
  )
}
