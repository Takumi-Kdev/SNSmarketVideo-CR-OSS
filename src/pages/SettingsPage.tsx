import { useState, useEffect } from 'react'
import { apiGet, apiPost, apiPut } from '../api'

interface AllSettings {
  api_keys: Record<string, { key: string; env: string }>
  email: Record<string, any>
  tailscale: Record<string, any>
  storage: Record<string, any>
  system: Record<string, any>
  workspaces: any[]
}

interface CleanupCandidate {
  id: string; name: string; reason: string; video_count: number; last_modified: string; output_size_mb: number
}

const TABS = ['APIキー', 'メール', 'Tailscale', 'ストレージ', 'システム', 'ワークスペース', 'クリーンアップ']

export default function SettingsPage() {
  const [settings, setSettings] = useState<AllSettings | null>(null)
  const [activeTab, setActiveTab] = useState(0)
  const [candidates, setCandidates] = useState<CleanupCandidate[]>([])
  const [saveMsg, setSaveMsg] = useState('')
  const [formData, setFormData] = useState<Record<string, any>>({})

  useEffect(() => { loadSettings(); loadCandidates() }, [])

  async function loadSettings() {
    const s = await apiGet<AllSettings>('/api/settings/all')
    setSettings(s)
    setFormData({
      api_keys: { ...s.api_keys },
      email: { ...s.email },
      storage: { ...s.storage },
      system: { ...s.system },
    })
  }

  async function loadCandidates() {
    setCandidates(await apiGet<CleanupCandidate[]>('/api/workspace/cleanup/candidates'))
  }

  async function saveCategory() {
    const catKey = ['api_keys', 'email', 'storage', 'system'][activeTab] || ''
    if (!catKey || activeTab >= 4) return
    await apiPut('/api/settings/update', { category: catKey, data: formData[catKey] || {} })
    setSaveMsg(`${TABS[activeTab]}の設定を保存しました`)
    setTimeout(() => setSaveMsg(''), 3000)
    loadSettings()
  }

  async function deleteWorkspaces(ids: string[]) {
    if (!confirm(`${ids.length}件のワークスペースを削除します。この操作は元に戻せません。`)) return
    await apiPost('/api/workspace/cleanup/execute', { ids })
    loadCandidates()
    loadSettings()
  }

  async function doBackup() {
    try {
      const resp = await fetch('/api/settings/backup', { method: 'POST' })
      const blob = await resp.blob()
      const url = URL.createObjectURL(blob)
      const a = document.createElement('a'); a.href = url; a.download = 'backup.zip'; a.click()
      setSaveMsg('バックアップをダウンロードしました')
    } catch { setSaveMsg('バックアップに失敗しました') }
    setTimeout(() => setSaveMsg(''), 3000)
  }

  async function copySettings(fromId: string) {
    const toId = prompt('コピー先のワークスペースIDを入力してください:')
    if (!toId) return
    const r: any = await apiPost('/api/workspace/copy_settings', { from_id: fromId, to_id: toId })
    setSaveMsg(r?.message || 'コピーしました')
    setTimeout(() => setSaveMsg(''), 3000)
  }

  if (!settings) return <div className="p-6 text-center text-slate-400">読み込み中...</div>

  return (
    <div className="p-4 md:p-6 max-w-4xl mx-auto">
      <h2 className="text-2xl font-bold text-white mb-4">設定</h2>

      {saveMsg && <div className="bg-green-500/20 border border-green-500/30 text-green-400 px-4 py-2 rounded-lg mb-4 text-sm">{saveMsg}</div>}

      {/* Tabs */}
      <div className="flex flex-wrap gap-1 mb-6">
        {TABS.map((tab, i) => (
          <button key={i} onClick={() => setActiveTab(i)}
            className={`px-4 py-2 rounded-lg text-sm transition-colors ${activeTab === i ? 'bg-indigo-600 text-white' : 'bg-slate-700 text-slate-300 hover:bg-slate-600'}`}>
            {tab}
          </button>
        ))}
      </div>

      {/* API Keys Tab */}
      {activeTab === 0 && (
        <div className="space-y-4">
          {Object.entries(settings.api_keys).map(([key, val]) => (
            <div key={key}>
              <label className="text-sm text-slate-300 block mb-1">{key} <span className="text-slate-500">({val.env})</span></label>
              <input type="password" value={(formData.api_keys as any)?.[key]?.key || ''}
                onChange={(e) => {
                  const d: any = { ...formData.api_keys, [key]: { ...(formData.api_keys as any)[key], key: e.target.value } }
                  setFormData((p: any) => ({ ...p, api_keys: d }))
                }}
                className="w-full bg-slate-800 border border-slate-600 rounded-lg px-3 py-2 text-white text-sm focus:outline-none focus:border-indigo-500"
              />
            </div>
          ))}
          <button onClick={() => saveCategory()} className="bg-indigo-600 hover:bg-indigo-500 text-white px-4 py-2 rounded-lg text-sm">APIキーを保存</button>
        </div>
      )}

      {/* Email Tab */}
      {activeTab === 1 && (
        <div className="space-y-4">
          {Object.entries(settings.email).filter(([k]) => k !== 'smtp_pass').map(([key]) => (
            <div key={key}><label className="text-sm text-slate-300 block mb-1">{key}</label>
              <input type="text" value={(formData.email as any)?.[key] || ''}
                onChange={(e) => { const d = { ...formData.email, [key]: e.target.value }; setFormData((p: any) => ({ ...p, email: d })) }}
                className="w-full bg-slate-800 border border-slate-600 rounded-lg px-3 py-2 text-white text-sm focus:outline-none focus:border-indigo-500" />
            </div>
          ))}
          <div><label className="text-sm text-slate-300 block mb-1">SMTPパスワード</label>
            <input type="password" value={(formData.email as any)?.smtp_pass || ''}
              onChange={(e) => { const d = { ...formData.email, smtp_pass: e.target.value }; setFormData((p: any) => ({ ...p, email: d })) }}
              className="w-full bg-slate-800 border border-slate-600 rounded-lg px-3 py-2 text-white text-sm focus:outline-none focus:border-indigo-500" />
          </div>
          <button onClick={() => saveCategory()} className="bg-indigo-600 hover:bg-indigo-500 text-white px-4 py-2 rounded-lg text-sm">メール設定を保存</button>
        </div>
      )}

      {/* Tailscale Tab */}
      {activeTab === 2 && (
        <div className="bg-slate-800 rounded-xl border border-slate-700 p-4 space-y-3">
          <div className="flex items-center gap-3">
            <span className={`w-3 h-3 rounded-full ${settings.tailscale.connected ? 'bg-green-400' : settings.tailscale.installed ? 'bg-yellow-400' : 'bg-red-400'}`} />
            <span className="text-white text-sm">{settings.tailscale.connected ? '接続中' : settings.tailscale.installed ? '未接続' : '未インストール'}</span>
          </div>
          <p className="text-slate-400 text-sm">IP: {settings.tailscale.ip || 'N/A'}</p>
          <p className="text-slate-400 text-sm">DNS: {settings.tailscale.dns_name || 'N/A'}</p>
          <p className="text-slate-500 text-xs">Tailscaleの管理は tailscale CLI または公式アプリから行ってください。</p>
        </div>
      )}

      {/* Storage Tab */}
      {activeTab === 3 && (
        <div className="space-y-4">
          {[
            { key: 'auto_compress', label: '自動圧縮', type: 'checkbox' },
            { key: 'compress_threshold_mb', label: '圧縮閾値 (MB)', type: 'number' },
            { key: 'compress_quality', label: '圧縮後画質', type: 'select', options: ['low', 'medium', 'high'] },
            { key: 'auto_archive', label: '自動まとめ', type: 'checkbox' },
            { key: 'retention_days', label: '保持期間 (日)', type: 'number' },
            { key: 'archive_interval_hours', label: '実行間隔 (時間)', type: 'number' },
          ].map(({ key, label, type, options }: any) => (
            <div key={key}><label className="text-sm text-slate-300 block mb-1">{label}</label>
              {type === 'checkbox' ? (
                <input type="checkbox" checked={(formData.storage as any)?.[key] || false}
                  onChange={(e) => { const d = { ...formData.storage, [key]: e.target.checked }; setFormData((p: any) => ({ ...p, storage: d })) }}
                  className="w-4 h-4" />
              ) : type === 'select' ? (
                <select value={(formData.storage as any)?.[key] || ''}
                  onChange={(e) => { const d = { ...formData.storage, [key]: e.target.value }; setFormData((p: any) => ({ ...p, storage: d })) }}
                  className="w-full bg-slate-800 border border-slate-600 rounded-lg px-3 py-2 text-white text-sm">
                  {options.map((o: string) => <option key={o} value={o}>{o}</option>)}
                </select>
              ) : (
                <input type={type} value={(formData.storage as any)?.[key] || 0}
                  onChange={(e) => { const d = { ...formData.storage, [key]: e.target.value }; setFormData((p: any) => ({ ...p, storage: d })) }}
                  className="w-full bg-slate-800 border border-slate-600 rounded-lg px-3 py-2 text-white text-sm focus:outline-none focus:border-indigo-500" />
              )}
            </div>
          ))}
          <button onClick={() => saveCategory()} className="bg-indigo-600 hover:bg-indigo-500 text-white px-4 py-2 rounded-lg text-sm">ストレージ設定を保存</button>
        </div>
      )}

      {/* System Tab */}
      {activeTab === 4 && (
        <div className="space-y-4">
          {[
            { key: 'log_level', label: 'ログレベル', type: 'select', options: ['DEBUG', 'INFO', 'WARNING', 'ERROR'] },
            { key: 'max_concurrent', label: '同時実行数 (1-5)', type: 'number' },
            { key: 'api_timeout', label: 'APIタイムアウト (秒)', type: 'number' },
            { key: 'debug_mode', label: 'デバッグモード', type: 'checkbox' },
            { key: 'auto_cleanup_workspaces', label: '30日未使用WSを自動削除', type: 'checkbox' },
          ].map(({ key, label, type, options }: any) => (
            <div key={key}><label className="text-sm text-slate-300 block mb-1">{label}</label>
              {type === 'checkbox' ? (
                <input type="checkbox" checked={(formData.system as any)?.[key] || false}
                  onChange={(e) => { const d = { ...formData.system, [key]: e.target.checked }; setFormData((p: any) => ({ ...p, system: d })) }}
                  className="w-4 h-4" />
              ) : type === 'select' ? (
                <select value={(formData.system as any)?.[key] || 'INFO'}
                  onChange={(e) => { const d = { ...formData.system, [key]: e.target.value }; setFormData((p: any) => ({ ...p, system: d })) }}
                  className="w-full bg-slate-800 border border-slate-600 rounded-lg px-3 py-2 text-white text-sm">
                  {options.map((o: string) => <option key={o} value={o}>{o}</option>)}
                </select>
              ) : (
                <input type={type} value={(formData.system as any)?.[key] || 0}
                  onChange={(e) => { const d = { ...formData.system, [key]: e.target.value }; setFormData((p: any) => ({ ...p, system: d })) }}
                  className="w-full bg-slate-800 border border-slate-600 rounded-lg px-3 py-2 text-white text-sm focus:outline-none focus:border-indigo-500" />
              )}
            </div>
          ))}
          <div className="flex gap-3">
            <button onClick={() => saveCategory()} className="bg-indigo-600 hover:bg-indigo-500 text-white px-4 py-2 rounded-lg text-sm">システム設定を保存</button>
            <button onClick={doBackup} className="bg-slate-600 hover:bg-slate-500 text-white px-4 py-2 rounded-lg text-sm">設定バックアップ</button>
          </div>
        </div>
      )}

      {/* Workspaces Tab */}
      {activeTab === 5 && (
        <div className="space-y-3">
          {settings.workspaces.map((ws: any) => (
            <div key={ws.id} className="bg-slate-800 rounded-xl border border-slate-700 p-4">
              <div className="flex items-center justify-between">
                <div>
                  <h4 className="text-white font-semibold">{ws.name}</h4>
                  <p className="text-xs text-slate-400">ID: {ws.id?.slice(0, 8)} | {ws.mode} | {ws.video_style} | {ws.tts_engine}</p>
                  <p className="text-xs text-slate-500">作成: {new Date(ws.created_at).toLocaleDateString()} | 更新: {new Date(ws.updated_at).toLocaleDateString()}</p>
                </div>
                <button onClick={() => copySettings(ws.id)} className="bg-slate-600 hover:bg-slate-500 text-slate-300 text-xs px-3 py-1.5 rounded-lg">設定コピー</button>
              </div>
            </div>
          ))}
        </div>
      )}

      {/* Cleanup Tab */}
      {activeTab === 6 && (
        <div className="space-y-4">
          <p className="text-slate-400 text-sm">削除候補のワークスペース ({candidates.length}件)</p>
          {candidates.length === 0 ? (
            <p className="text-slate-500 text-sm py-8 text-center">削除候補はありません</p>
          ) : (
            <>
              <div className="space-y-2">
                {candidates.map((c) => (
                  <div key={c.id} className="bg-slate-800 rounded-lg border border-slate-600 p-3 flex items-center justify-between">
                    <div>
                      <p className="text-white text-sm">{c.name || c.id.slice(0, 8)}</p>
                      <p className="text-xs text-slate-400">{c.reason}</p>
                      <p className="text-xs text-slate-500">動画: {c.video_count}本 | {c.output_size_mb}MB | {new Date(c.last_modified).toLocaleDateString()}</p>
                    </div>
                    <button onClick={() => deleteWorkspaces([c.id])}
                      className="bg-red-600/20 hover:bg-red-600/40 text-red-400 text-xs px-3 py-1.5 rounded-lg">削除</button>
                  </div>
                ))}
              </div>
              {candidates.length > 1 && (
                <button onClick={() => deleteWorkspaces(candidates.map(c => c.id))}
                  className="bg-red-600 hover:bg-red-500 text-white px-4 py-2 rounded-lg text-sm">全件削除 ({candidates.length}件)</button>
              )}
            </>
          )}
        </div>
      )}
    </div>
  )
}
