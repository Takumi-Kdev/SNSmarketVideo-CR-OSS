# Changelog

## v1.0.0 (2026-07-25) - Initial Release

### Core Features
- Workspace management (Short/Horizontal/Edit modes + Horizontal-to-Short conversion)
- AI-powered video generation with multi-agent orchestration (TrendAnalyzer, ScriptWriter, Director, Editor, QualityChecker)
- DeepSeek API integration with rule-based fallback parser
- Blender 3D/2D animation generation with 6 scene templates (Room, Outdoor, Studio, Space, Underwater, Abstract)
- Rigify character animation: 3 characters (Human, Cat, Robot) x 6 motions (Walk, Run, Jump, Wave, Dance, Idle)
- Windows SAPI + Piper TTS engines with automatic fallback
- FFmpeg video encoding with AMF GPU encoder support (AMD Radeon)
- Text overlay (telop) and subtitle burning (Whisper integration)
- BGM generation via MusicGen/AudioCraft

### SNS Integration
- YouTube Data API v3: OAuth 2.0 authentication + video upload
- Multi-platform publishing with AI-generated titles/descriptions/hashtags
- Analytics dashboard with view/like/comment tracking
- Multi-format export: 9:16 (TikTok), 16:9 (YouTube), 1:1 (Instagram)

### Infrastructure
- FastAPI backend with SQLite database
- React 19 + TypeScript + Tailwind CSS 4 frontend
- WebSocket real-time state synchronization
- Mobile-responsive web interface for remote control
- Embedded HTTP server (LAN access from smartphone)
- Performance metrics tracking (CPU/GPU/memory/operation duration)
- Trend collection (Brave Search API → pytrends → Google RSS fallback)

### Tools Auto-Setup
- FFmpeg auto-download and installation
- Piper TTS binary download + Japanese voice model
- MusicGen pip install with error analysis
- OpenCV auto-install for face detection
- Blender path auto-detection (dynamic version scanning)
- Noto Sans JP font fallback download

### Batch & Queue
- Priority-based batch generation queue (asyncio.PriorityQueue)
- WebSocket progress broadcasting
- Task history tracking in database

## v0.1.0 (Initial Prototype)
- Basic FastAPI + React setup
- Workspace CRUD
- Simple TTS + telop video generation
