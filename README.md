# Short Video Maker v1.0

SNSマーケティング向け動画創作オーケストレーションシステム。
台本作成から3Dアニメーション、音声合成、編集、SNS投稿までをAIエージェントが自律的に実行します。

## 機能概要

| カテゴリ | 機能 |
|---|---|
| 動画生成 | 3Dアニメーション(Blender+Rigify) / テロップ解説 / 横→ショート変換 |
| AI連携 | DeepSeek台本生成 / トレンド分析 / マルチエージェント協調 |
| 音声 | Piper高品質TTS / Windows SAPI / MusicGen BGM生成 |
| 字幕 | Whisper音声認識→自動字幕焼き込み |
| SNS | YouTube投稿 / TikTok出力 / マルチプラットフォーム同時投稿 |
| UI | Reactデスクトップ + スマホ同期(WebSocket) |

## 動作環境

- Windows 10/11
- Python 3.11+
- Node.js 24+
- 推奨: AMD Ryzen 7 5700X, 32GB RAM, Radeon RX 7800 XT (16GB)

## クイックスタート

```bash
pip install -r requirements.txt
npm install
npm run build
python run.py
# → http://localhost:8899 (デスクトップUI)
# → http://<PC-IP>:8899/mobile (スマホ同期)
```

## 外部ツール

| ツール | 必須 | 自動セットアップ |
|---|---|---|
| FFmpeg | ✅ | 自動DL・展開 |
| Blender | 任意(3D) | 自動検出+手動パス |
| Piper TTS | 推奨 | 自動DL+モデル取得 |
| MusicGen | 任意(BGM) | pip install |
| OpenCV | 任意(顔検出) | pip install |
| ComfyUI | 任意(画像) | 手動パス設定 |

## APIキー設定(任意)

- `DEEPSEEK_API_KEY` - DeepSeek API (台本生成・指示解析)
- `BRAVE_API_KEY` - Brave Search API (トレンド収集)
- `YOUTUBE_CLIENT_ID` / `YOUTUBE_CLIENT_SECRET` - YouTube投稿

## プロジェクト構造

```
short-video-maker/
├── backend/           # Python FastAPI
│   ├── engines/       # TTS, Animation, Music, Cropper, Rigify, Whisper, etc.
│   ├── llm/           # DeepSeek API + ScriptWriter
│   ├── analytics/     # SNS Analytics
│   ├── sns/           # YouTube/TikTok publishers
│   ├── trends/        # Brave Search API
│   └── ...
├── src/               # React + TypeScript frontend
├── tools/             # Auto-downloaded tools (FFmpeg, Piper)
├── assets/            # Blender templates, fonts
└── run.py             # Launcher
```

## ライセンス

MIT License - 詳細は [LICENSE](LICENSE) を参照。
