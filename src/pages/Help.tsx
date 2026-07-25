export default function Help() {
  return (
    <div className="p-4 md:p-6 max-w-4xl mx-auto">
      <h2 className="text-2xl font-bold text-white mb-2">ヘルプ & 説明書</h2>
      <p className="text-slate-400 mb-8">Short Video Maker の使い方ガイド</p>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        <Section
          title="1. インストール方法"
          content={
            <>
              <p>アプリをダウンロード後、インストーラーを実行してください。</p>
              <p className="mt-2">初回起動時にセットアップウィザードが表示されます。FFmpeg は必須、Ollama・VOICEVOX・Blender は必要に応じてインストールしてください。</p>
            </>
          }
        />
        <Section
          title="2. ワークスペースの作成"
          content={
            <>
              <p>左メニューの「新規作成」からワークスペースを作成します。</p>
              <ul className="list-disc ml-4 mt-2 space-y-1">
                <li><strong>ショート動画</strong>: TikTok/YouTube Shorts向け縦型</li>
                <li><strong>横動画</strong>: 通常のYouTube向け</li>
                <li><strong>既存動画編集</strong>: 手持ちの動画を編集</li>
              </ul>
            </>
          }
        />
        <Section
          title="3. 動画の生成"
          content={
            <>
              <p>ワークスペースを開き、下部の入力欄に自然言語で指示を送信します。</p>
              <p className="mt-2">例: 「ターゲットZ世代向けのショートを3本、明るいBGMで」</p>
              <p className="mt-2">AIエージェントが自動的に台本作成→音声合成→編集→出力まで実行します。</p>
            </>
          }
        />
        <Section
          title="4. スマホ同期"
          content={
            <>
              <p>PCと同じLANに接続したスマホのブラウザからアクセスできます。</p>
              <ol className="list-decimal ml-4 mt-2 space-y-1">
                <li>PCアプリを起動</li>
                <li>設定から「Web同期を有効化」</li>
                <li>表示されたURLにスマホからアクセス</li>
              </ol>
            </>
          }
        />
        <Section
          title="5. トラブルシューティング"
          content={
            <>
              <p className="font-semibold">動画が生成されない</p>
              <p>FFmpegが正しくインストールされているか確認してください。セットアップ画面で再チェックできます。</p>
              <p className="font-semibold mt-3">エラーが表示される</p>
              <p>ログファイルは <code className="bg-slate-700 px-1.5 py-0.5 rounded text-xs">C:\Users\(ユーザー名)\AppData\Roaming\short-video-maker\logs\</code> に保存されます。</p>
            </>
          }
        />
        <Section
          title="6. よくある質問"
          content={
            <>
              <p className="font-semibold">Q: 完全に無料ですか？</p>
              <p>ローカルツールのみを使う場合は無料です。DeepSeek APIなどの外部APIは従量課金です。</p>
              <p className="font-semibold mt-3">Q: 動作環境は？</p>
              <p>推奨: Windows 10/11, Ryzen 7以上, 32GB RAM, GPUメモリ12GB以上</p>
            </>
          }
        />
      </div>
    </div>
  )
}

function Section({ title, content }: { title: string; content: React.ReactNode }) {
  return (
    <div className="bg-slate-800 rounded-xl border border-slate-700 p-5">
      <h3 className="text-base font-bold text-white mb-3">{title}</h3>
      <div className="text-sm text-slate-300 leading-relaxed">{content}</div>
    </div>
  )
}
