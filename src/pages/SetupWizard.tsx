import { useState, useEffect, useRef } from 'react'
import { apiGet, apiPost } from '../api'

interface ToolInfo {
  name: string; icon: string; essential: boolean; category: string
  status: string; path: string; version: string; details: string
  download_url?: string; manual_url?: string; help: string; size_mb: number
}

interface ProgressInfo {
  status: string; percent: number; message: string
}

type TabKey = 'all' | 'media' | '3d' | 'tts' | 'music' | 'automation' | 'network'

const TABS: { key: TabKey; label: string }[] = [
  { key: 'all', label: 'すべて' },
  { key: 'media', label: '動画/音声' },
  { key: '3d', label: '3D' },
  { key: 'tts', label: '音声合成' },
  { key: 'music', label: 'BGM' },
  { key: 'automation', label: '自動化' },
  { key: 'network', label: 'ネットワーク' },
]

export default function SetupWizard() {
  const [tools, setTools] = useState<Record<string, ToolInfo>>({})
  const [loading, setLoading] = useState(true)
  const [activeTab, setActiveTab] = useState<TabKey>('all')
  const [progress, setProgress] = useState<Record<string, ProgressInfo>>({})
  const [manualPath, setManualPath] = useState('')
  const [showBlenderPath, setShowBlenderPath] = useState(false)
  const pollingRef = useRef<ReturnType<typeof setInterval> | undefined>(undefined)

  useEffect(() => {
    loadTools()
    return () => { if (pollingRef.current) clearInterval(pollingRef.current) }
  }, [])

  async function loadTools() {
    setLoading(true)
    const data = await apiGet<Record<string, ToolInfo>>('/api/tools/status')
    setTools(data)
    setLoading(false)
  }

  async function installTool(toolId: string) {
    setProgress((p: any) => ({ ...p, [toolId]: { status: 'starting', percent: 0, message: '開始...' } }))
    await apiPost('/api/tools/install', { tool_id: toolId })
    startPolling(toolId)
  }

  function startPolling(toolId: string) {
    if (pollingRef.current) clearInterval(pollingRef.current)
    pollingRef.current = setInterval(async () => {
      const p = await apiGet<Record<string, ProgressInfo>>(`/api/tools/progress?tool_id=${toolId}`)
      if (p && p[toolId]) {
        setProgress((prev: any) => ({ ...prev, [toolId]: p[toolId] }))
        if (['complete', 'error', 'complete_no_model'].includes(p[toolId].status)) {
          if (pollingRef.current) clearInterval(pollingRef.current)
          pollingRef.current = undefined
          setTimeout(loadTools, 500)
        }
      }
    }, 500)
  }

  async function setBlenderPath() {
    if (!manualPath.trim()) return
    await apiPost('/api/tools/blender/path', { path: manualPath.trim() })
    setShowBlenderPath(false)
    loadTools()
  }

  async function downloadFont() {
    await apiPost('/api/tools/fonts/download', {})
    loadTools()
  }

  const filtered = Object.entries(tools).filter(([, t]) => activeTab === 'all' || t.category === activeTab)
  const installed = Object.values(tools).filter(t => t.status === 'installed').length
  const total = Object.values(tools).length

  return (
    <div className="p-4 md:p-6 max-w-4xl mx-auto">
      <h2 className="text-2xl font-bold text-white mb-2">セットアップウィザード</h2>
      <p className="text-slate-400 mb-6">外部ツールの検出とインストール</p>

      {/* Summary */}
      <div className="grid grid-cols-3 gap-3 mb-6">
        <div className="bg-slate-800 rounded-xl border border-slate-700 p-3 text-center">
          <p className="text-2xl font-bold text-white">{installed}/{total}</p>
          <p className="text-xs text-slate-400">インストール済み</p>
        </div>
        <div className="bg-slate-800 rounded-xl border border-slate-700 p-3 text-center">
          <p className="text-2xl font-bold text-green-400">{Object.values(tools).filter(t => t.essential && t.status === 'installed').length}</p>
          <p className="text-xs text-slate-400">必須ツールOK</p>
        </div>
        <div className="bg-slate-800 rounded-xl border border-slate-700 p-3 text-center">
          <button onClick={loadTools} disabled={loading} className="text-indigo-400 hover:text-indigo-300 text-sm">
            {loading ? '読み込み中...' : '🔄 再スキャン'}
          </button>
          <p className="text-xs text-slate-400 mt-1">最新状態を取得</p>
        </div>
      </div>

      {/* Tabs */}
      <div className="flex flex-wrap gap-1 mb-4">
        {TABS.map(tab => (
          <button key={tab.key} onClick={() => setActiveTab(tab.key)}
            className={`px-3 py-1.5 rounded-lg text-xs transition-colors ${activeTab === tab.key ? 'bg-indigo-600 text-white' : 'bg-slate-700 text-slate-300 hover:bg-slate-600'}`}>
            {tab.label}
          </button>
        ))}
      </div>

      {/* Tool Cards */}
      <div className="space-y-3">
        {filtered.map(([toolId, tool]) => {
          const p = progress[toolId]
          const isBusy = p && ['starting', 'downloading', 'extracting', 'installing', 'downloading_model', 'verifying'].includes(p.status)
          const statusColor = tool.status === 'installed' ? 'border-green-500/30 bg-green-500/5' :
            tool.status === 'partial' ? 'border-yellow-500/30 bg-yellow-500/5' : 'border-slate-600 bg-slate-700/50'

          return (
            <div key={toolId} className={`rounded-xl border ${statusColor} p-4`}>
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-3">
                  <span className="text-2xl">{tool.icon}</span>
                  <div>
                    <div className="flex items-center gap-2">
                      <p className="font-semibold text-white text-sm">{tool.name}</p>
                      {tool.essential && <span className="bg-red-500/20 text-red-400 text-[10px] px-1.5 py-0.5 rounded">必須</span>}
                      <span className="text-[10px] text-slate-500">{tool.size_mb}MB</span>
                    </div>
                    <p className="text-xs text-slate-400 mt-0.5">{tool.help}</p>
                    {tool.details && <p className="text-xs mt-0.5" style={{ color: tool.status === 'installed' ? '#4ade80' : tool.status === 'partial' ? '#facc15' : '#94a3b8' }}>{tool.details}</p>}
                  </div>
                </div>
                <StatusBadge status={tool.status} />
              </div>

              {/* Progress bar */}
              {p && isBusy && (
                <div className="mt-3">
                  <div className="flex justify-between text-xs text-slate-400 mb-1">
                    <span>{p.message}</span><span>{p.percent}%</span>
                  </div>
                  <div className="w-full bg-slate-700 rounded-full h-2">
                    <div className="bg-indigo-500 h-2 rounded-full transition-all duration-500" style={{ width: `${p.percent}%` }} />
                  </div>
                </div>
              )}

              {/* Error message */}
              {p?.status === 'error' && (
                <p className="mt-2 text-xs text-red-400">{p.message}</p>
              )}

              {/* Action buttons */}
              {!isBusy && tool.status !== 'installed' && (
                <div className="mt-3 flex gap-2 flex-wrap">
                  {toolId === 'ffmpeg' || toolId === 'piper' ? (
                    <button onClick={() => installTool(toolId)}
                      className="bg-indigo-600 hover:bg-indigo-500 text-white text-xs px-3 py-1.5 rounded-lg transition-colors">
                      自動インストール
                    </button>
                  ) : toolId === 'opencv' || toolId === 'musicgen' || toolId === 'playwright' || toolId === 'whisper' ? (
                    <button onClick={() => installTool(toolId)}
                      className="bg-indigo-600 hover:bg-indigo-500 text-white text-xs px-3 py-1.5 rounded-lg transition-colors">
                      pip install
                    </button>
                  ) : null}
                  {toolId === 'blender' && (
                    <button onClick={() => setShowBlenderPath(!showBlenderPath)}
                      className="bg-slate-600 hover:bg-slate-500 text-slate-300 text-xs px-3 py-1.5 rounded-lg transition-colors">
                      パスを設定
                    </button>
                  )}
                  {tool.manual_url && (
                    <a href={tool.manual_url} target="_blank"
                      className="bg-slate-600/50 hover:bg-slate-500/50 text-slate-400 text-xs px-3 py-1.5 rounded-lg transition-colors">
                      手動インストール ↗
                    </a>
                  )}
                </div>
              )}

              {/* Blender path input */}
              {showBlenderPath && toolId === 'blender' && !isBusy && (
                <div className="mt-3 flex gap-2">
                  <input type="text" value={manualPath} onChange={e => setManualPath(e.target.value)}
                    placeholder="C:\Program Files\Blender Foundation\Blender X.X\blender.exe"
                    className="flex-1 bg-slate-900 border border-slate-600 rounded px-3 py-1.5 text-white text-xs focus:outline-none focus:border-indigo-500" />
                  <button onClick={setBlenderPath}
                    className="bg-indigo-600 hover:bg-indigo-500 text-white text-xs px-3 py-1.5 rounded-lg whitespace-nowrap">設定</button>
                </div>
              )}
            </div>
          )
        })}
      </div>

      <div className="mt-8 pt-6 border-t border-slate-700 flex gap-4">
        <button onClick={downloadFont}
          className="bg-slate-700 hover:bg-slate-600 text-slate-300 text-sm px-4 py-2 rounded-lg transition-colors">
          日本語フォントをダウンロード
        </button>
      </div>
    </div>
  )
}

function StatusBadge({ status }: { status: string }) {
  const map: Record<string, { text: string; className: string }> = {
    installed: { text: '利用可能', className: 'bg-green-500/20 text-green-400' },
    partial: { text: '一部完了', className: 'bg-yellow-500/20 text-yellow-400' },
    not_installed: { text: '未導入', className: 'bg-slate-500/20 text-slate-400' },
    unknown: { text: '不明', className: 'bg-slate-500/20 text-slate-400' },
  }
  const { text, className } = map[status] || map.unknown
  return <span className={`px-2 py-0.5 rounded-full text-xs font-medium ${className}`}>{text}</span>
}
