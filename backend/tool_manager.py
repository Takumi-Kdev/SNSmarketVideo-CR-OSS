import os
import sys
import json
import subprocess
import urllib.request
import zipfile
import shutil
import threading
from pathlib import Path
from datetime import datetime, timezone

TOOLS_DIR = Path(__file__).parent.parent / "tools"
FFMPEG_DIR = TOOLS_DIR / "ffmpeg"
FFMPEG_BIN = FFMPEG_DIR / "bin" / "ffmpeg.exe"
FFPROBE_BIN = FFMPEG_DIR / "bin" / "ffprobe.exe"
PIPER_DIR = TOOLS_DIR / "piper"
PIPER_EXE = PIPER_DIR / "piper.exe"
PIPER_MODEL_DIR = PIPER_DIR / "models"
FONTS_DIR = TOOLS_DIR / "fonts"
NOTO_FONT = FONTS_DIR / "NotoSansJP-Regular.ttf"

_progress_state: dict[str, dict] = {}

BLENDER_COMMON = [
    r"C:\Program Files\Blender Foundation\Blender 5.5",
    r"C:\Program Files\Blender Foundation\Blender 5.4",
    r"C:\Program Files\Blender Foundation\Blender 5.3",
    r"C:\Program Files\Blender Foundation\Blender 5.2",
    r"C:\Program Files\Blender Foundation\Blender 5.1",
    r"C:\Program Files\Blender Foundation\Blender 5.0",
    r"C:\Program Files\Blender Foundation\Blender 4.5",
    r"C:\Program Files\Blender Foundation\Blender 4.4",
    r"C:\Program Files\Blender Foundation\Blender 4.3",
    r"C:\Program Files\Blender Foundation\Blender 4.2",
    r"C:\Program Files\Blender Foundation\Blender 4.1",
    r"C:\Program Files\Blender Foundation\Blender 4.0",
    r"C:\Program Files\Blender Foundation\Blender",
]

TOOL_DEFINITIONS = {
    "ffmpeg": {
        "name": "FFmpeg",
        "icon": "🎬",
        "essential": True,
        "category": "media",
        "download_url": "https://www.gyan.dev/ffmpeg/builds/ffmpeg-release-essentials.zip",
        "help": "動画のエンコード・編集に必須です。",
        "manual_url": "https://ffmpeg.org/download.html",
        "size_mb": 120,
    },
    "blender": {
        "name": "Blender",
        "icon": "🎨",
        "essential": False,
        "category": "3d",
        "download_url": "https://www.blender.org/download/",
        "help": "3D/2Dアニメーション生成に使用します（任意）。",
        "manual_url": "https://www.blender.org/download/",
        "size_mb": 350,
    },
    "piper": {
        "name": "Piper TTS",
        "icon": "🔊",
        "essential": False,
        "category": "tts",
        "download_url": "https://github.com/rhasspy/piper/releases",
        "help": "高品質な日本語音声合成に使用します（任意）。",
        "manual_url": "https://github.com/rhasspy/piper/releases",
        "size_mb": 50,
    },
    "musicgen": {
        "name": "MusicGen",
        "icon": "🎵",
        "essential": False,
        "category": "music",
        "help": "BGM自動生成に使用します（任意）。pip install audiocraft で導入。",
        "manual_url": "https://github.com/facebookresearch/audiocraft",
        "size_mb": 500,
    },
    "playwright": {
        "name": "Playwright",
        "icon": "🤖",
        "essential": False,
        "category": "automation",
        "help": "Rumble自動投稿に使用します（任意）。pip install playwright で導入。",
        "manual_url": "https://playwright.dev/python/",
        "size_mb": 200,
    },
    "opencv": {
        "name": "OpenCV",
        "icon": "👁",
        "essential": False,
        "category": "media",
        "help": "顔検出クロップに使用します（任意）。pip install opencv-python で導入。",
        "manual_url": "https://pypi.org/project/opencv-python/",
        "size_mb": 50,
    },
    "whisper": {
        "name": "Whisper",
        "icon": "🎙",
        "essential": False,
        "category": "media",
        "help": "音声認識・字幕生成に使用します（任意）。pip install openai-whisper で導入。",
        "manual_url": "https://github.com/openai/whisper",
        "size_mb": 1500,
    },
    "tailscale": {
        "name": "Tailscale",
        "icon": "🔗",
        "essential": False,
        "category": "network",
        "download_url": "https://tailscale.com/download",
        "help": "外出先からのリモートアクセスに使用します（推奨）。",
        "manual_url": "https://tailscale.com/download/windows",
        "size_mb": 30,
    },
}


def get_all_tools_status() -> dict:
    """Get status of all external tools."""
    result = {}
    for tool_id, info in TOOL_DEFINITIONS.items():
        status = _check_tool(tool_id)
        result[tool_id] = {**info, **status}
    return result


def _check_tool(tool_id: str) -> dict:
    checks = {
        "ffmpeg": _check_ffmpeg,
        "blender": _check_blender,
        "piper": _check_piper,
        "musicgen": _check_import_based("audiocraft"),
        "playwright": _check_import_based("playwright"),
        "opencv": _check_import_based("cv2"),
        "whisper": _check_import_based("whisper"),
        "tailscale": _check_tailscale,
    }
    checker = checks.get(tool_id, lambda: {"status": "unknown", "path": "", "version": "", "details": ""})
    return checker()


def _check_ffmpeg() -> dict:
    path = ""
    version = ""
    for p in [str(FFMPEG_BIN)] + [os.path.join(d, "ffmpeg.exe") for d in os.environ.get("PATH", "").split(os.pathsep) if os.path.exists(os.path.join(d, "ffmpeg.exe"))]:
        if os.path.exists(p):
            path = p
            break
    if not path:
        # Try where command
        try:
            r = subprocess.run(["where", "ffmpeg"], capture_output=True, text=True, timeout=5)
            if r.returncode == 0 and r.stdout.strip():
                path = r.stdout.strip().split("\n")[0].strip()
        except Exception:
            pass
    if path:
        try:
            r = subprocess.run([path, "-version"], capture_output=True, timeout=5)
            out = r.stdout.decode("utf-8", errors="replace") if r.stdout else ""
            if out:
                version = out.split("\n")[0].split("version")[-1].strip().split()[0] if "version" in out else out.strip()[:30]
        except Exception:
            pass
    return {"status": "installed" if path else "not_installed", "path": path, "version": version, "details": f"Path: {path}" if path else "未検出"}


def _check_blender() -> dict:
    path = ""
    version = ""
    for d in BLENDER_COMMON:
        exe = os.path.join(d, "blender.exe")
        if os.path.exists(exe):
            path = exe
            break
    if not path:
        foundation = r"C:\Program Files\Blender Foundation"
        if os.path.isdir(foundation):
            for entry in sorted(os.listdir(foundation), reverse=True):
                exe = os.path.join(foundation, entry, "blender.exe")
                if os.path.exists(exe):
                    path = exe
                    break
    if not path:
        try:
            r = subprocess.run(["where", "blender"], capture_output=True, text=True, timeout=5)
            if r.returncode == 0 and r.stdout.strip():
                path = r.stdout.strip().split("\n")[0].strip()
        except Exception:
            pass
    if path:
        try:
            r = subprocess.run([path, "--version"], capture_output=True, timeout=5)
            out = r.stdout.decode("utf-8", errors="replace") if r.stdout else ""
            if out:
                version = out.strip().split("\n")[0].split()[-1] if out.strip() else out.strip()[:30]
        except Exception:
            pass
    return {"status": "installed" if path else "not_installed", "path": path, "version": version, "details": f"Path: {path}" if path else "未検出"}


def _check_piper() -> dict:
    exe_exists = PIPER_EXE.exists()
    models = list(PIPER_MODEL_DIR.glob("*.onnx")) if PIPER_MODEL_DIR.exists() else []
    if exe_exists and models:
        return {"status": "installed", "path": str(PIPER_EXE), "version": "piper", "details": f"Models: {len(models)}"}
    if exe_exists:
        return {"status": "partial", "path": str(PIPER_EXE), "version": "piper", "details": "バイナリのみ（音声モデル未ダウンロード）"}
    return {"status": "not_installed", "path": "", "version": "", "details": "未インストール"}


def _check_import_based(module_name: str):
    def _inner() -> dict:
        try:
            mod = __import__(module_name)
            ver = getattr(mod, "__version__", "installed")
            return {"status": "installed", "path": "", "version": str(ver), "details": f"Python module: {module_name}"}
        except ImportError:
            return {"status": "not_installed", "path": "", "version": "", "details": f"pip install {module_name}"}
    return _inner


def _check_tailscale() -> dict:
    try:
        from .tailscale import get_tailscale_status
        ts = get_tailscale_status()
        if ts.get("connected"):
            return {"status": "installed", "path": "", "version": "", "details": f"Online (IP: {ts.get('ip', '')})"}
        if ts.get("installed"):
            return {"status": "partial", "path": "", "version": "", "details": "インストール済み（未接続）"}
        return {"status": "not_installed", "path": "", "version": "", "details": "未インストール"}
    except Exception:
        return {"status": "not_installed", "path": "", "version": "", "details": "未インストール"}


# ─── Download / Install ───

def get_progress(tool_id: str = "") -> dict:
    if tool_id:
        return _progress_state.get(tool_id, {"status": "idle", "percent": 0, "message": ""})
    return {k: v for k, v in _progress_state.items()}


def install_tool(tool_id: str):
    installers = {
        "ffmpeg": _install_ffmpeg,
        "piper": _install_piper,
        "opencv": _install_pip,
        "musicgen": _install_pip,
        "playwright": _install_pip,
        "whisper": _install_pip,
    }
    fn = installers.get(tool_id)
    if fn:
        _progress_state[tool_id] = {"status": "starting", "percent": 0, "message": "インストールを開始..."}
        t = threading.Thread(target=fn, args=(tool_id,), daemon=True)
        t.start()
        return {"status": "started", "tool": tool_id}
    return {"status": "error", "message": f"自動インストール非対応: {tool_id}"}


def _install_ffmpeg(tool_id: str):
    try:
        _progress_state[tool_id] = {"status": "downloading", "percent": 10, "message": "FFmpegをダウンロード中..."}
        url = TOOL_DEFINITIONS["ffmpeg"]["download_url"]
        tmp = TOOLS_DIR / "_ffmpeg_dl.zip"
        TOOLS_DIR.mkdir(parents=True, exist_ok=True)
        urllib.request.urlretrieve(url, str(tmp))

        _progress_state[tool_id] = {"status": "extracting", "percent": 50, "message": "展開中..."}
        extract_dir = TOOLS_DIR / "_ffmpeg_extract"
        if extract_dir.exists():
            shutil.rmtree(str(extract_dir), ignore_errors=True)
        if FFMPEG_DIR.exists():
            shutil.rmtree(str(FFMPEG_DIR), ignore_errors=True)

        with zipfile.ZipFile(tmp, "r") as zf:
            zf.extractall(str(extract_dir))

        # Find ffmpeg.exe in extracted files and move to tools/ffmpeg/
        for root, _, files in os.walk(str(extract_dir)):
            if "ffmpeg.exe" in files and "bin" in root.split(os.sep):
                bin_dir = Path(root)
                ffmpeg_root = bin_dir.parent
                shutil.move(str(ffmpeg_root), str(FFMPEG_DIR))
                break

        shutil.rmtree(str(extract_dir), ignore_errors=True)
        try:
            os.unlink(str(tmp))
        except Exception:
            pass

        if FFMPEG_BIN.exists():
            _progress_state[tool_id] = {"status": "complete", "percent": 100, "message": "FFmpegインストール完了"}
        else:
            _progress_state[tool_id] = {"status": "error", "percent": 0, "message": "ffmpeg.exeが見つかりません。手動インストール: https://ffmpeg.org/download.html"}
    except Exception as e:
        _progress_state[tool_id] = {"status": "error", "percent": 0, "message": f"ダウンロード失敗: {str(e)[:80]}"}


def _install_piper(tool_id: str):
    try:
        _progress_state[tool_id] = {"status": "downloading", "percent": 10, "message": "Piperバイナリをダウンロード中..."}
        PIPER_DIR.mkdir(parents=True, exist_ok=True)
        PIPER_MODEL_DIR.mkdir(parents=True, exist_ok=True)

        url = "https://github.com/rhasspy/piper/releases/latest/download/piper_windows_amd64.zip"
        tmp = PIPER_DIR / "_piper.zip"
        urllib.request.urlretrieve(url, str(tmp))

        _progress_state[tool_id] = {"status": "extracting", "percent": 50, "message": "Piperを展開中..."}
        extract_dir = TOOLS_DIR / "_piper_extract"
        if extract_dir.exists():
            shutil.rmtree(str(extract_dir), ignore_errors=True)

        with zipfile.ZipFile(tmp, "r") as zf:
            zf.extractall(str(extract_dir))

        found = False
        for root, _, files in os.walk(str(extract_dir)):
            for f in files:
                src = os.path.join(root, f)
                dst = PIPER_DIR / f
                shutil.copy2(src, str(dst))
                if f.lower() == "piper.exe":
                    found = True

        shutil.rmtree(str(extract_dir), ignore_errors=True)
        try:
            os.unlink(str(tmp))
        except Exception:
            pass

        if not found:
            _progress_state[tool_id] = {"status": "error", "percent": 0, "message": "piper.exe が見つかりませんでした"}
            return

        # Download voice model
        _progress_state[tool_id] = {"status": "downloading_model", "percent": 70, "message": "音声モデルをダウンロード中..."}
        model_url = "https://huggingface.co/rhasspy/piper-voices/resolve/main/ja/ja_JP/ryoko/low/ja_JP-ryoko-low.onnx"
        try:
            req = urllib.request.Request(model_url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=120) as resp:
                with open(PIPER_MODEL_DIR / "ja_JP-ryoko-low.onnx", "wb") as f:
                    f.write(resp.read())
            # Also try to get config
            try:
                urllib.request.urlretrieve(model_url + ".json", str(PIPER_MODEL_DIR / "ja_JP-ryoko-low.onnx.json"))
            except Exception:
                pass
        except Exception as e:
            _progress_state[tool_id] = {"status": "complete_no_model", "percent": 85, "message": f"バイナリOK。モデルDL失敗: {str(e)[:40]}"}
            return

        if PIPER_EXE.exists() and list(PIPER_MODEL_DIR.glob("*.onnx")):
            _progress_state[tool_id] = {"status": "complete", "percent": 100, "message": "Piperインストール完了"}
        else:
            _progress_state[tool_id] = {"status": "complete_no_model", "percent": 85, "message": "バイナリOK。モデル手動DL: tools/piper/models/ に .onnx を配置"}
    except Exception as e:
        _progress_state[tool_id] = {"status": "error", "percent": 0, "message": f"ダウンロード失敗: {str(e)[:80]}"}


def _install_pip(tool_id: str):
    pkg_map = {"opencv": "opencv-python", "musicgen": "audiocraft", "playwright": "playwright", "whisper": "openai-whisper"}
    pkg = pkg_map.get(tool_id, tool_id)
    _progress_state[tool_id] = {"status": "installing", "percent": 20, "message": f"pip install {pkg} を実行中..."}

    try:
        r = subprocess.run([sys.executable, "-m", "pip", "install", pkg], capture_output=True, timeout=300)
        _progress_state[tool_id] = {"status": "verifying", "percent": 80, "message": "インストール確認中..."}

        module_map = {"opencv": "cv2", "musicgen": "audiocraft", "playwright": "playwright", "whisper": "whisper"}
        mod = module_map.get(tool_id, tool_id)
        try:
            __import__(mod)
            if tool_id == "playwright":
                subprocess.run([sys.executable, "-m", "playwright", "install", "chromium"], capture_output=True, timeout=120)
            _progress_state[tool_id] = {"status": "complete", "percent": 100, "message": f"{TOOL_DEFINITIONS[tool_id]['name']} インストール完了"}
        except ImportError:
            stderr = r.stderr.decode("utf-8", errors="replace") if r.stderr else ""
            if "Microsoft Visual C++" in stderr or "build tools" in stderr.lower():
                msg = "VC++ビルドツールが必要です: https://visualstudio.microsoft.com/downloads/#build-tools-for-visual-studio-2022"
            else:
                msg = f"pip install に失敗しました。手動実行: pip install {pkg}"
            _progress_state[tool_id] = {"status": "error", "percent": 0, "message": msg}
    except Exception as e:
        _progress_state[tool_id] = {"status": "error", "percent": 0, "message": f"インストール失敗: {str(e)[:80]}"}


def download_font():
    FONTS_DIR.mkdir(parents=True, exist_ok=True)
    if NOTO_FONT.exists():
        return {"status": "ok", "message": "Already installed"}
    try:
        url = "https://github.com/googlefonts/noto-cjk/raw/main/Sans/OTF/Japanese/NotoSansCJKjp-Regular.otf"
        urllib.request.urlretrieve(url, str(NOTO_FONT))
        return {"status": "ok", "message": f"Installed: {NOTO_FONT.name}"}
    except Exception as e:
        return {"status": "error", "message": str(e)[:80]}


def get_font_path() -> str:
    if NOTO_FONT.exists():
        return str(NOTO_FONT).replace("\\", "/")
    for p in [r"C:\Windows\Fonts\meiryo.ttc", r"C:\Windows\Fonts\msgothic.ttc", r"C:\Windows\Fonts\yugothib.ttc"]:
        if os.path.exists(p):
            return p.replace("\\", "/")
    return ""
