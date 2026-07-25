import { useState, useEffect, useRef } from 'react'
import { apiGet, apiPost } from '../api'

interface ToolStatus {
  name: string
  installed: boolean
  version: string | null
  path: string | null
}

interface DownloadProgress {
  status: string
  percent: number
  message: string
}

export default function SetupWizard() {
  const [tools, setTools] = useState<ToolStatus[]>([])
  const [checking, setChecking] = useState(false)
  const [ffmpegProgress, setFfmpegProgress] = useState<DownloadProgress>({ status: 'idle', percent: 0, message: '' })
  const [piperProgress, setPiperProgress] = useState<DownloadProgress>({ status: 'idle', percent: 0, message: '' })
  const [manualFfmpeg, setManualFfmpeg] = useState('')
  const [showManualFfmpeg, setShowManualFfmpeg] = useState(false)
  const [manualBlender, setManualBlender] = useState('')
  const [showManualBlender, setShowManualBlender] = useState(false)
  const pollingRef = useRef<ReturnType<typeof setInterval> | null>(null)
  const piperPollRef = useRef<ReturnType<typeof setInterval> | null>(null)

  useEffect(() => {
    checkTools()
    return () => {
      if (pollingRef.current) clearInterval(pollingRef.current)
      if (piperPollRef.current) clearInterval(piperPollRef.current)
    }
  }, [])

  const checkTools = async () => {
    setChecking(true)
    try {
      const result = await apiGet<ToolStatus[]>('/api/tools')
      setTools(result)
    } catch { /* retry */ }
    setChecking(false)
  }

  const startFfmpegDownload = async () => {
    setFfmpegProgress({ status: 'downloading', percent: 0, message: 'ダウンロードを開始...' })
    try {
      await apiPost('/api/tools/ffmpeg/download')
      pollProgress('/api/tools/ffmpeg/progress', setFfmpegProgress, pollingRef, checkTools)
    } catch {
      setFfmpegProgress({ status: 'error', percent: 0, message: '開始に失敗' })
    }
  }

  const startFfmpegManual = async () => {
    if (!manualFfmpeg.trim()) return
    setFfmpegProgress({ status: 'installing', percent: 0, message: '確認中...' })
    try {
      await apiPost('/api/tools/ffmpeg/download', { path: manualFfmpeg.trim() })
      pollProgress('/api/tools/ffmpeg/progress', setFfmpegProgress, pollingRef, checkTools)
    } catch {
      setFfmpegProgress({ status: 'error', percent: 0, message: '開始に失敗' })
    }
  }

  const startPiperDownload = async () => {
    setPiperProgress({ status: 'downloading', percent: 0, message: 'ダウンロードを開始...' })
    try {
      await apiPost('/api/tools/piper/download')
      pollProgress('/api/tools/piper/progress', setPiperProgress, piperPollRef, checkTools)
    } catch {
      setPiperProgress({ status: 'error', percent: 0, message: '開始に失敗' })
    }
  }

  const setBlenderPath = async () => {
    if (!manualBlender.trim()) return
    try {
      await apiPost('/api/tools/blender/path', { path: manualBlender.trim() })
      checkTools()
    } catch { /* ignore */ }
  }

  const downloadFont = async () => {
    try {
      await apiPost('/api/tools/fonts/download')
    } catch { /* ignore */ }
  }

  const pollProgress = (
    url: string,
    setter: (p: DownloadProgress) => void,
    ref: React.MutableRefObject<ReturnType<typeof setInterval> | null>,
    onDone: () => void,
  ) => {
    if (ref.current) clearInterval(ref.current)
    ref.current = setInterval(async () => {
      try {
        const p = await apiGet<DownloadProgress>(url)
        setter(p)
        if (p.status === 'complete' || p.status === 'error') {
          if (ref.current) clearInterval(ref.current)
          ref.current = null
          setTimeout(onDone, 500)
        }
      } catch { /* ignore */ }
    }, 500)
  }

  const isFfmpegBusy = ['downloading', 'extracting', 'installing'].includes(ffmpegProgress.status)
  const isPiperBusy = ['downloading', 'extracting', 'downloading_model'].includes(piperProgress.status)

  return (
    <div className="p-4 md:p-6 max-w-2xl mx-auto">
      <h2 className="text-2xl font-bold text-white mb-2">セットアップウィザード</h2>
      <p className="text-slate-400 mb-6">必要な外部ツールの検出とインストール</p>

      <div className="bg-slate-800 rounded-xl border border-slate-700 p-6 mb-6">
        <div className="flex items-center justify-between mb-4">
          <p className="text-sm font-semibold text-white">
            検出結果: {tools.filter((t) => t.installed).length} / {tools.length} ツール導入済み
          </p>
          <button
            onClick={checkTools}
            disabled={checking}
            className="bg-slate-700 hover:bg-slate-600 text-slate-300 text-xs px-4 py-1.5 rounded-lg transition-colors"
          >
            {checking ? '...' : '再スキャン'}
          </button>
        </div>

        <div className="space-y-3">
          {tools.map((tool) => {
            const isFFmpeg = tool.name === 'FFmpeg'
            const isPiper = tool.name.startsWith('Piper')
            const isBlender = tool.name === 'Blender'

            return (
              <div
                key={tool.name}
                className={`p-4 rounded-lg border ${
                  tool.installed ? 'border-green-500/30 bg-green-500/5' : 'border-slate-600 bg-slate-700/50'
                }`}
              >
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-3">
                    <span className={`text-lg ${tool.installed ? '' : 'opacity-30'}`}>
                      {isFFmpeg ? '🎬' : isBlender ? '🎨' : isPiper ? '🔊' : tool.name.includes('Ollama') ? '🧠' : tool.name.includes('ComfyUI') ? '🖼' : tool.name.includes('MusicGen') ? '🎵' : '🔧'}
                    </span>
                    <div>
                      <p className="text-sm font-medium text-white">{tool.name}</p>
                      {tool.installed ? (
                        <p className="text-xs text-green-400">
                          {tool.version ? (tool.version.length > 20 ? 'v...' + tool.version.slice(-18) : `v${tool.version}`) : ''}
                        </p>
                      ) : (
                        <p className="text-xs text-slate-500">未インストール</p>
                      )}
                    </div>
                  </div>
                  <span className={`inline-block w-3 h-3 rounded-full ${tool.installed ? 'bg-green-400' : 'bg-slate-500'}`} />
                </div>

                {!tool.installed && isFFmpeg && (
                  <div className="mt-3 pt-3 border-t border-slate-600/50">
                    {ffmpegProgress.status !== 'idle' && <ProgressBar progress={ffmpegProgress} />}
                    {!isFfmpegBusy && ffmpegProgress.status !== 'complete' && (
                      <div className="flex gap-2 flex-wrap">
                        <button onClick={startFfmpegDownload} className="bg-indigo-600 hover:bg-indigo-500 text-white text-xs px-3 py-1.5 rounded-lg transition-colors">自動DL</button>
                        <button onClick={() => setShowManualFfmpeg(!showManualFfmpeg)} className="bg-slate-600 hover:bg-slate-500 text-slate-300 text-xs px-3 py-1.5 rounded-lg transition-colors">手動指定</button>
                      </div>
                    )}
                    {isFfmpegBusy && <p className="text-xs text-indigo-400 animate-pulse mt-2">処理中...</p>}
                    {showManualFfmpeg && !isFfmpegBusy && (
                      <div className="mt-2 flex gap-2">
                        <input type="text" value={manualFfmpeg} onChange={(e) => setManualFfmpeg(e.target.value)} placeholder="C:\ffmpeg または ZIPファイル" className="flex-1 bg-slate-900 border border-slate-600 rounded px-3 py-1.5 text-white text-xs placeholder:text-slate-500 focus:outline-none focus:border-indigo-500" />
                        <button onClick={startFfmpegManual} className="bg-indigo-600 hover:bg-indigo-500 text-white text-xs px-3 py-1.5 rounded-lg transition-colors whitespace-nowrap">インポート</button>
                      </div>
                    )}
                  </div>
                )}

                {!tool.installed && isPiper && (
                  <div className="mt-3 pt-3 border-t border-slate-600/50">
                    {piperProgress.status !== 'idle' && <ProgressBar progress={piperProgress} />}
                    {!isPiperBusy && piperProgress.status !== 'complete' && (
                      <button onClick={startPiperDownload} className="bg-indigo-600 hover:bg-indigo-500 text-white text-xs px-3 py-1.5 rounded-lg transition-colors">ダウンロード</button>
                    )}
                    {isPiperBusy && <p className="text-xs text-indigo-400 animate-pulse mt-2">処理中...</p>}
                  </div>
                )}

                {!tool.installed && isBlender && (
                  <div className="mt-3 pt-3 border-t border-slate-600/50">
                    <button onClick={() => setShowManualBlender(!showManualBlender)} className="bg-slate-600 hover:bg-slate-500 text-slate-300 text-xs px-3 py-1.5 rounded-lg transition-colors">パスを設定</button>
                    <a href="https://www.blender.org/download/" target="_blank" className="ml-2 text-indigo-400 hover:text-indigo-300 text-xs">公式サイト→</a>
                    {showManualBlender && (
                      <div className="mt-2 flex gap-2">
                        <input type="text" value={manualBlender} onChange={(e) => setManualBlender(e.target.value)} placeholder="blender.exe のフルパス" className="flex-1 bg-slate-900 border border-slate-600 rounded px-3 py-1.5 text-white text-xs placeholder:text-slate-500 focus:outline-none focus:border-indigo-500" />
                        <button onClick={setBlenderPath} className="bg-indigo-600 hover:bg-indigo-500 text-white text-xs px-3 py-1.5 rounded-lg transition-colors whitespace-nowrap">設定</button>
                      </div>
                    )}
                  </div>
                )}

                {!tool.installed && (tool.name.includes('ComfyUI') || tool.name.includes('MusicGen')) && (
                  <div className="mt-3 pt-3 border-t border-slate-600/50">
                    <p className="text-xs text-slate-500">手動インストールが必要です（任意）</p>
                  </div>
                )}
              </div>
            )
          })}
        </div>
      </div>

      <div className="bg-slate-800/50 rounded-xl border border-slate-700 p-4">
        <h3 className="text-sm font-semibold text-white mb-2">その他</h3>
        <button onClick={downloadFont} className="text-xs text-indigo-400 hover:text-indigo-300 mr-4">日本語フォントをダウンロード</button>
      </div>
    </div>
  )
}

function ProgressBar({ progress }: { progress: DownloadProgress }) {
  return (
    <div className="mb-2">
      <div className="flex items-center justify-between mb-1">
        <span className="text-xs text-slate-400">{progress.message}</span>
        <span className="text-xs text-slate-500">{progress.percent}%</span>
      </div>
      <div className="w-full bg-slate-700 rounded-full h-2">
        <div
          className={`h-2 rounded-full transition-all duration-300 ${progress.status === 'error' ? 'bg-red-500' : progress.status === 'complete' ? 'bg-green-500' : 'bg-indigo-500'}`}
          style={{ width: `${progress.percent}%` }}
        />
      </div>
    </div>
  )
}
