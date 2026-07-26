import { useState, useEffect, useMemo } from 'react'
import { apiGet } from '../api'

interface PostEntry {
  platform: string
  video_id: string
  title: string
  views: number
  likes: number
  comments: number
  published_at: string
  thumbnail: string
  collected_at: string
  post_status: string
  scheduled_at: string
  platform_post_url: string
  error_message: string
}

interface PostStats {
  total: number
  platforms: Record<string, { total: number; avg_views: number; avg_likes: number; success_rate: number }>
  status_breakdown: Record<string, number>
}

const PLATFORM_ICONS: Record<string, string> = {
  youtube: '▶',
  tiktok: '♪',
  instagram: '📷',
  facebook: 'f',
  x: '𝕏',
  rumble: '⚡',
}

const PLATFORM_COLORS: Record<string, string> = {
  youtube: 'border-red-500 bg-red-500/10',
  tiktok: 'border-cyan-400 bg-cyan-400/10',
  instagram: 'border-pink-500 bg-pink-500/10',
  facebook: 'border-blue-600 bg-blue-600/10',
  x: 'border-slate-400 bg-slate-400/10',
  rumble: 'border-green-500 bg-green-500/10',
}

export default function PostsDashboard() {
  const [posts, setPosts] = useState<PostEntry[]>([])
  const [stats, setStats] = useState<PostStats | null>(null)
  const [scheduled, setScheduled] = useState<PostEntry[]>([])
  const [filter, setFilter] = useState({ platform: '', status: '', period: 'all' })
  const [selectedPost, setSelectedPost] = useState<PostEntry | null>(null)
  const [viewMode, setViewMode] = useState<'timeline' | 'calendar' | 'stats'>('timeline')

  useEffect(() => { loadPosts() }, [filter])
  useEffect(() => { loadStats(); loadScheduled() }, [])

  async function loadPosts() {
    const params = new URLSearchParams()
    if (filter.platform) params.set('platform', filter.platform)
    if (filter.status && filter.status !== 'all') params.set('status', filter.status)
    if (filter.period === 'today') {
      const d = new Date(); params.set('from_date', d.toISOString().split('T')[0])
    }
    try { setPosts(await apiGet<PostEntry[]>(`/api/posts/history?${params}`)) } catch { setPosts([]) }
  }

  async function loadStats() {
    try { setStats(await apiGet<PostStats>('/api/posts/stats')) } catch { setStats(null) }
  }

  async function loadScheduled() {
    try { setScheduled(await apiGet<PostEntry[]>('/api/posts/scheduled')) } catch { setScheduled([]) }
  }

  const topVideos = useMemo(() => [...posts].sort((a, b) => b.views - a.views).slice(0, 5), [posts])

  return (
    <div className="p-4 md:p-6 max-w-7xl mx-auto">
      <div className="flex items-center justify-between mb-6">
        <h2 className="text-2xl font-bold text-white">投稿状況</h2>
        <div className="flex gap-2">
          {(['timeline', 'calendar', 'stats'] as const).map((m) => (
            <button key={m} onClick={() => setViewMode(m)}
              className={`px-4 py-1.5 rounded-lg text-sm transition-colors ${
                viewMode === m ? 'bg-indigo-600 text-white' : 'bg-slate-700 text-slate-300'
              }`}>
              {m === 'timeline' ? 'タイムライン' : m === 'calendar' ? 'カレンダー' : '統計'}
            </button>
          ))}
        </div>
      </div>

      {/* Stats Summary Bar */}
      {stats && (
        <div className="grid grid-cols-2 md:grid-cols-4 gap-3 mb-6">
          <StatCard label="総投稿数" value={String(stats.total)} color="blue" />
          <StatCard label="成功率" value={`${Object.values(stats.platforms)[0]?.success_rate ?? 100}%`} color="green" />
          <StatCard label="平均視聴回数" value={String(Math.round(Object.values(stats.platforms).reduce((s, p) => s + p.avg_views, 0) / Math.max(1, Object.keys(stats.platforms).length)))} color="purple" />
          <StatCard label="予約投稿" value={String(scheduled.length)} color="amber" />
        </div>
      )}

      {/* Filters */}
      <div className="flex flex-wrap gap-3 mb-4">
        <select value={filter.platform} onChange={(e) => setFilter({ ...filter, platform: e.target.value })}
          className="bg-slate-800 border border-slate-600 rounded-lg px-3 py-1.5 text-white text-sm">
          <option value="">全プラットフォーム</option>
          {Object.keys(PLATFORM_ICONS).map((p) => (<option key={p} value={p}>{p}</option>))}
        </select>
        <select value={filter.status} onChange={(e) => setFilter({ ...filter, status: e.target.value })}
          className="bg-slate-800 border border-slate-600 rounded-lg px-3 py-1.5 text-white text-sm">
          <option value="all">全ステータス</option>
          <option value="success">成功</option>
          <option value="failed">失敗</option>
          <option value="pending">保留中</option>
        </select>
        <select value={filter.period} onChange={(e) => setFilter({ ...filter, period: e.target.value })}
          className="bg-slate-800 border border-slate-600 rounded-lg px-3 py-1.5 text-white text-sm">
          <option value="all">全期間</option>
          <option value="today">今日</option>
          <option value="week">今週</option>
          <option value="month">今月</option>
        </select>
      </div>

      {/* Timeline View */}
      {viewMode === 'timeline' && (
        <div className="space-y-4">
          {posts.length === 0 ? (
            <div className="text-center py-16 bg-slate-800/50 rounded-xl border border-dashed border-slate-600">
              <p className="text-slate-400">投稿履歴がありません</p>
              <p className="text-slate-500 text-sm mt-2">動画を生成してSNSに投稿すると、ここに表示されます</p>
            </div>
          ) : (
            posts.map((post, i) => (
              <div key={i} onClick={() => setSelectedPost(post)}
                className={`bg-slate-800 rounded-xl border-l-4 ${PLATFORM_COLORS[post.platform] || 'border-slate-600'} p-4 cursor-pointer hover:bg-slate-700/50 transition-colors`}>
                <div className="flex items-start justify-between">
                  <div className="flex gap-3">
                    <span className="text-2xl">{PLATFORM_ICONS[post.platform] || '?'}</span>
                    <div>
                      <h4 className="font-semibold text-white text-sm">{post.title || post.video_id}</h4>
                      <p className="text-xs text-slate-400 mt-1">
                        {post.platform} · {new Date(post.collected_at).toLocaleString()}
                      </p>
                      {post.error_message && <p className="text-xs text-red-400 mt-1">{post.error_message}</p>}
                    </div>
                  </div>
                  <div className="text-right">
                    <StatusBadge status={post.post_status} />
                    <div className="flex gap-3 mt-2 text-xs text-slate-400">
                      <span>👁 {post.views.toLocaleString()}</span>
                      <span>❤ {post.likes.toLocaleString()}</span>
                    </div>
                  </div>
                </div>
              </div>
            ))
          )}
        </div>
      )}

      {/* Calendar View */}
      {viewMode === 'calendar' && (
        <div className="bg-slate-800 rounded-xl border border-slate-700 p-4">
          <h3 className="text-sm font-semibold text-white mb-4">今月の投稿カレンダー</h3>
          <CalendarGrid posts={posts} scheduled={scheduled} />
        </div>
      )}

      {/* Stats View */}
      {viewMode === 'stats' && (
        <div className="space-y-6">
          {/* Platform Stats */}
          <div className="bg-slate-800 rounded-xl border border-slate-700 p-4">
            <h3 className="text-sm font-semibold text-white mb-4">プラットフォーム別統計</h3>
            <div className="grid grid-cols-2 md:grid-cols-3 gap-4">
              {stats && Object.entries(stats.platforms).map(([platform, data]) => (
                <div key={platform} className="bg-slate-700/50 rounded-lg p-3">
                  <div className="flex items-center gap-2 mb-2">
                    <span className="text-lg">{PLATFORM_ICONS[platform]}</span>
                    <span className="text-sm font-medium text-white">{platform}</span>
                  </div>
                  <div className="text-xs text-slate-400 space-y-1">
                    <p>投稿数: {data.total}</p>
                    <p>成功率: {data.success_rate}%</p>
                    <p>平均視聴: {data.avg_views.toLocaleString()}</p>
                    <p>平均いいね: {data.avg_likes.toLocaleString()}</p>
                  </div>
                </div>
              ))}
            </div>
          </div>

          {/* Top 5 Videos */}
          <div className="bg-slate-800 rounded-xl border border-slate-700 p-4">
            <h3 className="text-sm font-semibold text-white mb-4">Top 5 動画</h3>
            <div className="space-y-2">
              {topVideos.map((v, i) => (
                <div key={i} className="flex items-center justify-between bg-slate-700/30 rounded-lg p-3">
                  <div className="flex items-center gap-3">
                    <span className="text-lg font-bold text-indigo-400 w-6">#{i + 1}</span>
                    <div>
                      <p className="text-sm text-white">{v.title || v.video_id}</p>
                      <p className="text-xs text-slate-400">{PLATFORM_ICONS[v.platform]} {v.platform}</p>
                    </div>
                  </div>
                  <div className="text-right text-sm">
                    <p className="text-white font-semibold">{v.views.toLocaleString()}</p>
                    <p className="text-xs text-slate-400">views</p>
                  </div>
                </div>
              ))}
              {topVideos.length === 0 && <p className="text-slate-500 text-sm text-center py-4">データがまだありません</p>}
            </div>
          </div>

          {/* Scheduled Posts */}
          <div className="bg-slate-800 rounded-xl border border-slate-700 p-4">
            <h3 className="text-sm font-semibold text-white mb-4">予約投稿 ({scheduled.length}件)</h3>
            {scheduled.length === 0 ? (
              <p className="text-slate-500 text-sm text-center py-4">予約投稿はありません</p>
            ) : (
              <div className="space-y-2">
                {scheduled.map((s, i) => (
                  <div key={i} className="flex items-center justify-between bg-slate-700/30 rounded-lg p-2">
                    <span className="text-sm text-white">{s.title || s.video_id}</span>
                    <span className="text-xs text-slate-400">{PLATFORM_ICONS[s.platform]} {s.platform} · {s.scheduled_at ? new Date(s.scheduled_at).toLocaleString() : '未定'}</span>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      )}

      {/* Detail Panel Modal */}
      {selectedPost && (
        <div className="fixed inset-0 bg-black/70 z-50 flex items-center justify-center p-4" onClick={() => setSelectedPost(null)}>
          <div className="bg-slate-800 rounded-xl border border-slate-600 p-6 max-w-lg w-full max-h-[80vh] overflow-y-auto" onClick={(e) => e.stopPropagation()}>
            <div className="flex items-center justify-between mb-4">
              <h3 className="text-lg font-bold text-white">投稿詳細</h3>
              <button onClick={() => setSelectedPost(null)} className="text-slate-400 hover:text-white">✕</button>
            </div>
            <div className="space-y-3 text-sm">
              <div><span className="text-slate-400">タイトル:</span> <span className="text-white">{selectedPost.title}</span></div>
              <div><span className="text-slate-400">プラットフォーム:</span> <span className="text-white">{selectedPost.platform}</span></div>
              <div><span className="text-slate-400">ステータス:</span> <StatusBadge status={selectedPost.post_status} /></div>
              <div><span className="text-slate-400">投稿日時:</span> <span className="text-white">{new Date(selectedPost.collected_at).toLocaleString()}</span></div>
              <div><span className="text-slate-400">視聴回数:</span> <span className="text-white">{selectedPost.views.toLocaleString()}</span></div>
              <div><span className="text-slate-400">いいね:</span> <span className="text-white">{selectedPost.likes.toLocaleString()}</span></div>
              <div><span className="text-slate-400">コメント:</span> <span className="text-white">{selectedPost.comments.toLocaleString()}</span></div>
              {selectedPost.platform_post_url && (
                <div><span className="text-slate-400">URL:</span> <a href={selectedPost.platform_post_url} target="_blank" className="text-indigo-400 hover:text-indigo-300 break-all">{selectedPost.platform_post_url}</a></div>
              )}
              {selectedPost.error_message && (
                <div className="bg-red-500/10 border border-red-500/30 rounded p-2">
                  <span className="text-red-400 text-xs">{selectedPost.error_message}</span>
                </div>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  )
}

function StatCard({ label, value, color }: { label: string; value: string; color: string }) {
  const colorMap: Record<string, string> = { blue: 'from-blue-500/20 to-blue-600/20 border-blue-500/30', green: 'from-green-500/20 to-green-600/20 border-green-500/30', purple: 'from-purple-500/20 to-purple-600/20 border-purple-500/30', amber: 'from-amber-500/20 to-amber-600/20 border-amber-500/30' }
  return (
    <div className={`bg-gradient-to-br ${colorMap[color]} border rounded-xl p-3`}>
      <p className="text-xs text-slate-400">{label}</p>
      <p className="text-lg font-bold text-white mt-1">{value}</p>
    </div>
  )
}

function StatusBadge({ status }: { status: string }) {
  const map: Record<string, { text: string; className: string }> = {
    success: { text: '成功', className: 'bg-green-500/20 text-green-400' },
    failed: { text: '失敗', className: 'bg-red-500/20 text-red-400' },
    pending: { text: '保留', className: 'bg-amber-500/20 text-amber-400' },
    scheduled: { text: '予約', className: 'bg-blue-500/20 text-blue-400' },
    processing: { text: '処理中', className: 'bg-indigo-500/20 text-indigo-400 animate-pulse' },
    unknown: { text: '不明', className: 'bg-slate-500/20 text-slate-400' },
  }
  const { text, className } = map[status] || map.unknown
  return <span className={`px-2 py-0.5 rounded-full text-xs font-medium ${className}`}>{text}</span>
}

function CalendarGrid({ posts, scheduled }: { posts: PostEntry[]; scheduled: PostEntry[] }) {
  const now = new Date()
  const year = now.getFullYear()
  const month = now.getMonth()
  const daysInMonth = new Date(year, month + 1, 0).getDate()
  const firstDow = new Date(year, month, 1).getDay()

  const postDays = new Set(posts.map((p) => new Date(p.collected_at).getDate()))
  const scheduledDays = new Set(scheduled.map((s) => new Date(s.scheduled_at).getDate()))

  const weekdays = ['日', '月', '火', '水', '木', '金', '土']

  return (
    <div>
      <div className="grid grid-cols-7 gap-1 mb-2">
        {weekdays.map((d) => (
          <div key={d} className="text-center text-xs text-slate-500 py-1">{d}</div>
        ))}
      </div>
      <div className="grid grid-cols-7 gap-1">
        {Array.from({ length: firstDow }, (_, i) => (<div key={`e${i}`} />))}
        {Array.from({ length: daysInMonth }, (_, i) => {
          const day = i + 1
          const hasPost = postDays.has(day)
          const hasScheduled = scheduledDays.has(day)
          const isToday = day === now.getDate()
          return (
            <div key={day} className={`aspect-square rounded-lg flex flex-col items-center justify-center text-sm border ${isToday ? 'border-indigo-500 bg-indigo-500/10' : 'border-slate-700/50 bg-slate-700/20'}`}>
              <span className={`text-xs ${isToday ? 'text-indigo-400 font-bold' : 'text-slate-300'}`}>{day}</span>
              <div className="flex gap-0.5 mt-0.5">
                {hasPost && <span className="w-1.5 h-1.5 rounded-full bg-green-400" title="投稿あり" />}
                {hasScheduled && <span className="w-1.5 h-1.5 rounded-full bg-blue-400" title="予約投稿" />}
              </div>
            </div>
          )
        })}
      </div>
    </div>
  )
}
