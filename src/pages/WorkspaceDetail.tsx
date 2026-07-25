import { useParams, useNavigate } from 'react-router-dom'
import { useState, useEffect, useRef, useCallback } from 'react'
import type { Workspace, WorkspaceLog, VideoFile } from '../types'
import { apiGet, apiPost, apiDelete } from '../api'

const API_BASE = window.location.origin

export default function WorkspaceDetail() {
  const { id } = useParams<{ id: string }>()
  const navigate = useNavigate()
  const [workspace, setWorkspace] = useState<Workspace | null>(null)
  const [logs, setLogs] = useState<WorkspaceLog[]>([])
  const [videos, setVideos] = useState<VideoFile[]>([])
  const [command, setCommand] = useState('')
  const [isRunning, setIsRunning] = useState(false)
  const [notFound, setNotFound] = useState(false)
  const [toast, setToast] = useState<string | null>(null)
  const [previewVideo, setPreviewVideo] = useState<string | null>(null)
  const wsRef = useRef<WebSocket | null>(null)
  const logsEndRef = useRef<HTMLDivElement>(null)

  const showToast = useCallback((msg: string) => {
    setToast(msg)
    setTimeout(() => setToast(null), 5000)
  }, [])

  useEffect(() => {
    if (!id) return
    loadWorkspace()
    loadLogs()
    loadVideos()
    connectWs()

    const interval = setInterval(() => {
      loadLogs()
      loadVideos()
    }, 3000)

    return () => {
      clearInterval(interval)
      wsRef.current?.close()
    }
  }, [id])

  useEffect(() => {
    logsEndRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [logs])

  async function loadWorkspace() {
    try {
      const ws = await apiGet<Workspace & { error?: string }>(`/api/workspaces/${id}`)
      if ('error' in ws && ws.error) {
        setNotFound(true)
        return
      }
      setWorkspace(ws as Workspace)
    } catch {
      // retry later
    }
  }

  async function loadLogs() {
    try {
      const l = await apiGet<WorkspaceLog[]>(`/api/workspaces/${id}/logs`)
      setLogs(l)
    } catch {
      // ignore
    }
  }

  async function loadVideos() {
    try {
      const v = await apiGet<VideoFile[]>(`/api/workspaces/${id}/videos`)
      setVideos(v)
    } catch {
      // ignore
    }
  }

  function connectWs() {
    const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
    const ws = new WebSocket(`${protocol}//${window.location.host}/ws`)
    ws.onmessage = (e) => {
      try {
        const msg = JSON.parse(e.data)
        if (msg.type === 'log' && msg.workspace_id === id) {
          setLogs((prev) => {
            const exists = prev.some((l) => l.id === msg.log.id)
            if (exists) return prev
            return [msg.log, ...prev]
          })
        }
        if (msg.type === 'error' && msg.workspace_id === id) {
          showToast(msg.message)
        }
        if (msg.type === 'generation_complete' && msg.workspace_id === id) {
          setIsRunning(false)
          loadVideos()
          showToast('動画生成が完了しました')
        }
        if (msg.type === 'generation_failed' && msg.workspace_id === id) {
          setIsRunning(false)
          showToast('動画生成に失敗しました。FFmpegの設定を確認してください。')
        }
      } catch {
        // ignore
      }
    }
    ws.onclose = () => {
      setTimeout(connectWs, 3000)
    }
    wsRef.current = ws
  }

  const handleSendCommand = async () => {
    if (!command.trim() || isRunning || !id) return
    setIsRunning(true)
    try {
      await apiPost(`/api/workspaces/${id}/command`, { command })
      setCommand('')
    } catch {
      showToast('送信に失敗しました')
      setIsRunning(false)
    }
  }

  const handleDelete = async () => {
    if (!id) return
    if (!confirm('このワークスペースを削除しますか？')) return
    try {
      await apiDelete(`/api/workspaces/${id}`)
      navigate('/')
    } catch {
      showToast('削除に失敗しました')
    }
  }

  const handleOpenFolder = async () => {
    try {
      await apiPost('/api/open-folder', { path: `./output/${id}` })
    } catch {
      // ignore
    }
  }

  if (notFound) {
    return (
      <div className="p-6 text-center">
        <p className="text-slate-400">ワークスペースが見つかりません</p>
        <button onClick={() => navigate('/')} className="mt-4 text-indigo-400 text-sm">
          ダッシュボードに戻る
        </button>
      </div>
    )
  }

  if (!workspace) {
    return (
      <div className="p-6 text-center">
        <p className="text-slate-400">読み込み中...</p>
      </div>
    )
  }

  const modeLabel =
    workspace.mode === 'short' ? 'ショート' : workspace.mode === 'horizontal' ? '横動画' : '編集'

  return (
    <div className="p-4 md:p-6 max-w-5xl mx-auto">
      {toast && (
        <div className="fixed top-4 left-1/2 -translate-x-1/2 z-50 bg-red-500 text-white px-4 py-2.5 rounded-lg shadow-lg text-sm animate-bounce max-w-md text-center">
          {toast}
        </div>
      )}

      <div className="flex items-center justify-between mb-6">
        <div>
          <button
            onClick={() => navigate('/')}
            className="text-slate-400 hover:text-white text-sm mb-2 inline-block"
          >
            ← ダッシュボード
          </button>
          <h2 className="text-2xl font-bold text-white">{workspace.name}</h2>
          <p className="text-slate-400 text-sm">
            {modeLabel} · 作成: {new Date(workspace.created_at).toLocaleString()}
          </p>
        </div>
        <div className="flex items-center gap-3">
          {isRunning && (
            <span className="bg-green-500/20 text-green-400 px-3 py-1 rounded-full text-xs font-medium animate-pulse">
              処理中...
            </span>
          )}
          <button
            onClick={handleDelete}
            className="bg-red-600/20 hover:bg-red-600/40 text-red-400 text-xs px-3 py-1.5 rounded-lg transition-colors"
          >
            削除
          </button>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4 mb-6">
        <div className="lg:col-span-2">
          <div className="bg-slate-800 rounded-xl border border-slate-700 p-4">
            <h3 className="text-sm font-semibold text-white mb-3">エージェントログ</h3>
            <div className="space-y-2 max-h-60 overflow-y-auto">
              {logs.length === 0 ? (
                <p className="text-slate-500 text-sm py-8 text-center">
                  まだログがありません。下の指示欄からエージェントに指示を出してください。
                </p>
              ) : (
                <>
                  {logs.map((log) => (
                    <div
                      key={log.id}
                      className={`flex items-start gap-3 text-sm py-1.5 border-b border-slate-700/50 last:border-0 ${
                        log.level === 'error' ? 'text-red-400' : ''
                      }`}
                    >
                      <span className="text-xs text-slate-500 whitespace-nowrap mt-0.5">
                        {new Date(log.created_at).toLocaleTimeString()}
                      </span>
                      <span className="bg-slate-700 text-slate-300 px-1.5 py-0.5 rounded text-xs font-mono whitespace-nowrap">
                        {log.agent}
                      </span>
                      <span className="text-slate-300">{log.message}</span>
                    </div>
                  ))}
                  <div ref={logsEndRef} />
                </>
              )}
            </div>
          </div>
        </div>

        <div>
          <div className="bg-slate-800 rounded-xl border border-slate-700 p-4">
            <div className="flex items-center justify-between mb-3">
              <h3 className="text-sm font-semibold text-white">完成動画</h3>
              {videos.length > 0 && (
                <button
                  onClick={handleOpenFolder}
                  className="text-xs text-indigo-400 hover:text-indigo-300"
                >
                  フォルダを開く
                </button>
              )}
            </div>
            {videos.length === 0 ? (
              <p className="text-slate-500 text-sm py-4 text-center">動画はまだありません</p>
            ) : (
              <div className="space-y-3">
                {videos.map((v) => (
                  <div key={v.id} className="bg-slate-700/50 rounded-lg p-2">
                    <div className="flex items-center justify-between mb-1">
                      <span className="text-xs text-slate-300 truncate flex-1">{v.filename}</span>
                      <span className="text-xs text-slate-500 ml-2">
                        {(v.size_bytes / 1024 / 1024).toFixed(1)}MB
                      </span>
                    </div>
                    <button
                      onClick={() => setPreviewVideo(previewVideo === v.filename ? null : v.filename)}
                      className="text-xs text-indigo-400 hover:text-indigo-300"
                    >
                      {previewVideo === v.filename ? '閉じる' : 'プレビュー'}
                    </button>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      </div>

      {previewVideo && id && (
        <div className="mb-6 bg-slate-800 rounded-xl border border-slate-700 p-4">
          <div className="flex items-center justify-between mb-2">
            <h3 className="text-sm font-semibold text-white">プレビュー: {previewVideo}</h3>
            <button
              onClick={() => setPreviewVideo(null)}
              className="text-xs text-slate-400 hover:text-white"
            >
              閉じる
            </button>
          </div>
          <video
            controls
            autoPlay
            className="w-full max-h-96 rounded-lg bg-black"
            src={`${API_BASE}/api/video/${id}/${previewVideo}`}
          >
            お使いのブラウザは動画再生に対応していません。
          </video>
        </div>
      )}

      <div className="bg-slate-800 rounded-xl border border-slate-700 p-4">
        <h3 className="text-sm font-semibold text-white mb-3">自然言語で指示</h3>
        <div className="flex gap-2">
          <input
            type="text"
            value={command}
            onChange={(e) => setCommand(e.target.value)}
            onKeyDown={(e) => e.key === 'Enter' && handleSendCommand()}
            disabled={isRunning}
            placeholder="例: 今週のトレンドを反映したショートを3本、BGMはポップで作って"
            className="flex-1 bg-slate-900 border border-slate-600 rounded-lg px-4 py-2.5 text-white text-sm placeholder:text-slate-500 focus:outline-none focus:border-indigo-500 disabled:opacity-50"
          />
          <button
            onClick={handleSendCommand}
            disabled={!command.trim() || isRunning}
            className="bg-indigo-600 hover:bg-indigo-500 disabled:bg-slate-700 disabled:text-slate-500 text-white px-5 py-2.5 rounded-lg text-sm font-medium transition-colors whitespace-nowrap"
          >
            送信
          </button>
        </div>
      </div>
    </div>
  )
}
