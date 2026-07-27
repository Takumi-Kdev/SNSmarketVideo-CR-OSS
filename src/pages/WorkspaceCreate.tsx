import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import type { WorkspaceMode } from '../types'
import { apiPost } from '../api'
import type { Workspace } from '../types'

export default function WorkspaceCreate() {
  const navigate = useNavigate()
  const [name, setName] = useState('')
  const [mode, setMode] = useState<WorkspaceMode>('short')
  const [description, setDescription] = useState('')
  const [settings, setSettings] = useState('')
  const [videoStyle, setVideoStyle] = useState('telop')
  const [bgmMode, setBgmMode] = useState('none')
  const [ttsEngine, setTtsEngine] = useState('auto')
  const [subMode, setSubMode] = useState('')
  const [outputDir, setOutputDir] = useState('')
  const [loading, setLoading] = useState(false)

  const handleSubmit = async () => {
    if (!name.trim() || loading) return
    setLoading(true)
    try {
      const ws = await apiPost<Workspace>('/api/workspaces', {
        name,
        mode,
        description,
        settings,
        video_style: videoStyle,
        bgm_mode: bgmMode,
        tts_engine: ttsEngine,
        sub_mode: subMode,
        output_dir: outputDir,
      })
      navigate(`/workspace/${ws.id}`)
    } catch {
      alert('作成に失敗しました。バックエンドが起動しているか確認してください。')
    }
    setLoading(false)
  }

  const modes = [
    { id: 'short' as const, label: 'ショート動画', desc: 'TikTok / YouTube Shorts 向け縦型', icon: '📱' },
    { id: 'horizontal' as const, label: '横動画', desc: '通常のYouTube向け横型', icon: '🖥' },
    { id: 'edit' as const, label: '既存動画編集', desc: '入力ファイルを指定して編集', icon: '✂' },
  ]

  return (
    <div className="p-4 md:p-6 max-w-2xl mx-auto">
      <h2 className="text-2xl font-bold text-white mb-6">新規ワークスペース作成</h2>

      <div className="mb-6">
        <label className="block text-sm font-medium text-slate-300 mb-2">モード選択</label>
        <div className="grid grid-cols-3 gap-3">
          {modes.map((m) => (
            <button
              key={m.id}
              onClick={() => setMode(m.id)}
              className={`p-4 rounded-xl border-2 text-left transition-colors ${
                mode === m.id
                  ? 'border-indigo-500 bg-indigo-500/10'
                  : 'border-slate-600 bg-slate-800 hover:border-slate-500'
              }`}
            >
              <span className="text-2xl">{m.icon}</span>
              <p className="text-sm font-semibold text-white mt-2">{m.label}</p>
              <p className="text-xs text-slate-400 mt-1">{m.desc}</p>
            </button>
          ))}
        </div>
      </div>

      {mode === 'edit' && (
        <div className="mb-6">
          <label className="block text-sm font-medium text-slate-300 mb-2">変換タイプ</label>
          <div className="grid grid-cols-2 gap-3">
            <button
              onClick={() => setSubMode(subMode === 'h2s' ? '' : 'h2s')}
              className={`p-4 rounded-xl border-2 text-left transition-colors ${
                subMode === 'h2s'
                  ? 'border-indigo-500 bg-indigo-500/10'
                  : 'border-slate-600 bg-slate-800 hover:border-slate-500'
              }`}
            >
              <span className="text-2xl">📱</span>
              <p className="text-sm font-semibold text-white mt-2">横→ショート変換</p>
              <p className="text-xs text-slate-400 mt-1">横動画を縦型ショートに自動変換</p>
            </button>
            <button
              onClick={() => setSubMode(subMode === 'basic' ? '' : 'basic')}
              className={`p-4 rounded-xl border-2 text-left transition-colors ${
                subMode === 'basic'
                  ? 'border-indigo-500 bg-indigo-500/10'
                  : 'border-slate-600 bg-slate-800 hover:border-slate-500'
              }`}
            >
              <span className="text-2xl">✂</span>
              <p className="text-sm font-semibold text-white mt-2">そのまま編集</p>
              <p className="text-xs text-slate-400 mt-1">従来の編集モード</p>
            </button>
          </div>
        </div>
      )}

      <div className="mb-4">
        <label className="block text-sm font-medium text-slate-300 mb-2">ワークスペース名</label>
        <input
          type="text"
          value={name}
          onChange={(e) => setName(e.target.value)}
          placeholder="例: ブランドA_TikTok用"
          className="w-full bg-slate-800 border border-slate-600 rounded-lg px-4 py-2.5 text-white text-sm placeholder:text-slate-500 focus:outline-none focus:border-indigo-500"
        />
      </div>

      <div className="grid grid-cols-1 md:grid-cols-3 gap-4 mb-6">
        <div>
          <label className="block text-sm font-medium text-slate-300 mb-2">動画スタイル</label>
          <select
            value={videoStyle}
            onChange={(e) => setVideoStyle(e.target.value)}
            className="w-full bg-slate-800 border border-slate-600 rounded-lg px-3 py-2.5 text-white text-sm focus:outline-none focus:border-indigo-500"
          >
            <option value="telop">テロップ解説</option>
            <option value="3d">3Dアニメーション</option>
            <option value="2d">2Dアニメーション</option>
          </select>
        </div>
        <div>
          <label className="block text-sm font-medium text-slate-300 mb-2">音声エンジン</label>
          <select
            value={ttsEngine}
            onChange={(e) => setTtsEngine(e.target.value)}
            className="w-full bg-slate-800 border border-slate-600 rounded-lg px-3 py-2.5 text-white text-sm focus:outline-none focus:border-indigo-500"
          >
            <option value="auto">自動（最適なものを選択）</option>
            <option value="piper">Piper（高品質）</option>
            <option value="sapi">Windows SAPI（互換）</option>
          </select>
        </div>
        <div>
          <label className="block text-sm font-medium text-slate-300 mb-2">BGM</label>
          <select
            value={bgmMode}
            onChange={(e) => setBgmMode(e.target.value)}
            className="w-full bg-slate-800 border border-slate-600 rounded-lg px-3 py-2.5 text-white text-sm focus:outline-none focus:border-indigo-500"
          >
            <option value="none">なし</option>
            <option value="musicgen">MusicGenで自動生成</option>
            <option value="file">ユーザー指定ファイル</option>
          </select>
        </div>
      </div>

      <div className="mb-4">
        <label className="block text-sm font-medium text-slate-300 mb-2">説明</label>
        <textarea
          value={description}
          onChange={(e) => setDescription(e.target.value)}
          placeholder="ワークスペースの目的など"
          rows={3}
          className="w-full bg-slate-800 border border-slate-600 rounded-lg px-4 py-2.5 text-white text-sm placeholder:text-slate-500 focus:outline-none focus:border-indigo-500 resize-none"
        />
      </div>

      <div className="mb-6">
        <label className="block text-sm font-medium text-slate-300 mb-2">
          詳細設定（自然言語で自由記述）
        </label>
        <textarea
          value={settings}
          onChange={(e) => setSettings(e.target.value)}
          placeholder={
            '例:\nターゲット: Z世代 女性\nブランドトーン: カジュアル、親しみやすい\nBGM: ポップで明るい曲\nNGワード: ビジネス、難しい\n投稿頻度: 週3回'
          }
          rows={6}
          className="w-full bg-slate-800 border border-slate-600 rounded-lg px-4 py-2.5 text-white text-sm placeholder:text-slate-500 focus:outline-none focus:border-indigo-500 resize-none"
        />
      </div>

      <div className="mb-6">
        <label className="block text-sm font-medium text-slate-300 mb-2">作業ディレクトリ（空欄でデフォルト）</label>
        <input
          type="text"
          value={outputDir}
          onChange={(e) => setOutputDir(e.target.value)}
          placeholder="例: D:\MyVideos\ProjectA（空欄で自動設定）"
          className="w-full bg-slate-800 border border-slate-600 rounded-lg px-4 py-2.5 text-white text-sm placeholder:text-slate-500 focus:outline-none focus:border-indigo-500"
        />
        <p className="text-xs text-slate-500 mt-1">生成された動画はこのフォルダに保存されます。既存のフォルダを指定してもデータは消えません。</p>
      </div>

      <div className="flex gap-3">
        <button
          onClick={handleSubmit}
          disabled={!name.trim() || loading}
          className="bg-indigo-600 hover:bg-indigo-500 disabled:bg-slate-700 disabled:text-slate-500 text-white px-6 py-2.5 rounded-lg text-sm font-medium transition-colors"
        >
          {loading ? '作成中...' : 'ワークスペースを作成'}
        </button>
        <button
          onClick={() => navigate('/')}
          className="bg-slate-700 hover:bg-slate-600 text-slate-300 px-6 py-2.5 rounded-lg text-sm font-medium transition-colors"
        >
          キャンセル
        </button>
      </div>
    </div>
  )
}
