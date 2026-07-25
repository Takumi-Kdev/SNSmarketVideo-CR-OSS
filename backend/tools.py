import subprocess
import os
import platform
import zipfile
import shutil
import urllib.request
import tempfile
import threading
from pathlib import Path
from typing import Optional

TOOLS_DIR = Path(__file__).parent.parent / "tools"
FFMPEG_DIR = TOOLS_DIR / "ffmpeg"
FFMPEG_BIN = FFMPEG_DIR / "bin" / "ffmpeg.exe"
FFPROBE_BIN = FFMPEG_DIR / "bin" / "ffprobe.exe"

PIPER_DIR = TOOLS_DIR / "piper"
PIPER_EXE = PIPER_DIR / "piper.exe"
PIPER_MODEL_DIR = PIPER_DIR / "models"

FONTS_DIR = TOOLS_DIR / "fonts"
NOTO_FONT = FONTS_DIR / "NotoSansJP-Regular.ttf"
IPA_FONT = FONTS_DIR / "ipaexg.ttf"

_download_progress = {"status": "idle", "percent": 0, "message": ""}
_piper_progress = {"status": "idle", "percent": 0, "message": ""}

BLENDER_COMMON_PATHS = [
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
    r"C:\blender",
]
COMFYUI_COMMON_PATHS = [
    r"C:\ComfyUI",
    r"C:\ComfyUI_windows_portable",
    os.path.expanduser(r"~\ComfyUI"),
]


def get_download_progress() -> dict:
    return dict(_download_progress)


def get_ffmpeg_path() -> Optional[str]:
    """Resolve ffmpeg path: tools/ first, then PATH, then common locations."""
    if FFMPEG_BIN.exists():
        return str(FFMPEG_BIN)

    return find_executable("ffmpeg")


def get_ffprobe_path() -> Optional[str]:
    if FFPROBE_BIN.exists():
        return str(FFPROBE_BIN)
    return find_executable("ffprobe")


def find_executable(name: str) -> Optional[str]:
    common_paths = [
        r"C:\ffmpeg\bin",
        r"C:\Program Files\ffmpeg\bin",
        r"C:\Program Files (x86)\ffmpeg\bin",
        r"C:\ollama",
        r"C:\Program Files\Ollama",
        r"C:\Program Files\Blender Foundation\Blender",
        r"C:\blender",
        r"C:\VOICEVOX",
        r"C:\Program Files\VOICEVOX",
    ]

    for path_dir in os.environ.get("PATH", "").split(os.pathsep):
        exe = Path(path_dir) / f"{name}.exe"
        if exe.exists():
            return str(exe)

    for path_dir in common_paths:
        if os.path.isdir(path_dir):
            for root, _, files in os.walk(path_dir):
                for f in files:
                    if f.lower() == f"{name}.exe":
                        return os.path.join(root, f)
                break

    try:
        result = subprocess.run(["where", name], capture_output=True, text=True, timeout=10)
        if result.returncode == 0 and result.stdout.strip():
            return result.stdout.strip().split("\n")[0].strip()
    except Exception:
        pass

    return None


def download_ffmpeg(manual_path: Optional[str] = None):
    """Download and extract FFmpeg into tools/ directory. Runs in background thread."""
    global _download_progress

    if manual_path:
        _download_progress = {"status": "installing", "percent": 0, "message": "手動パスを確認中..."}
        src = Path(manual_path)
        if not src.exists():
            _download_progress = {"status": "error", "percent": 0, "message": f"指定されたパスが見つかりません: {manual_path}"}
            return
        if src.is_file() and src.suffix.lower() == ".zip":
            _extract_ffmpeg(src)
            return
        if src.is_dir():
            _copy_ffmpeg_dir(src)
            return
        _download_progress = {"status": "error", "percent": 0, "message": "ZIPファイルまたはディレクトリを指定してください"}
        return

    def _run():
        global _download_progress
        try:
            _download_progress = {"status": "downloading", "percent": 0, "message": "FFmpegをダウンロード中..."}

            url = "https://www.gyan.dev/ffmpeg/builds/ffmpeg-release-essentials.zip"
            tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".zip")
            tmp_path = tmp.name
            tmp.close()

            def report(blocknum, blocksize, totalsize):
                if totalsize > 0:
                    pct = min(int(blocknum * blocksize / totalsize * 100), 99)
                    _download_progress = {"status": "downloading", "percent": pct, "message": f"ダウンロード中... {pct}%"}

            urllib.request.urlretrieve(url, tmp_path, reporthook=report)

            _download_progress = {"status": "extracting", "percent": 99, "message": "展開中..."}
            _extract_ffmpeg(Path(tmp_path))

            try:
                os.unlink(tmp_path)
            except Exception:
                pass

        except Exception as e:
            _download_progress = {"status": "error", "percent": 0, "message": f"ダウンロード失敗: {str(e)}"}

    thread = threading.Thread(target=_run, daemon=True)
    thread.start()


def _extract_ffmpeg(zip_path: Path):
    global _download_progress
    try:
        TOOLS_DIR.mkdir(parents=True, exist_ok=True)
        if FFMPEG_DIR.exists():
            shutil.rmtree(FFMPEG_DIR, ignore_errors=True)

        with zipfile.ZipFile(zip_path, "r") as zf:
            members = [m for m in zf.namelist() if m.endswith(".exe") or m.endswith(".dll")]
            # Find the root directory inside the zip
            root_dirs = set()
            for name in zf.namelist():
                parts = name.replace("\\", "/").split("/")
                if parts[0]:
                    root_dirs.add(parts[0])
            root_dir = list(root_dirs)[0] if root_dirs else ""

            extract_dir = TOOLS_DIR / "_ffmpeg_extract"
            zf.extractall(extract_dir)

            src = extract_dir / root_dir if root_dir else extract_dir
            if not (src / "bin" / "ffmpeg.exe").exists():
                # Try finding ffmpeg.exe anywhere
                for root, _, files in os.walk(str(extract_dir)):
                    if "ffmpeg.exe" in files:
                        bin_dir = Path(root)
                        ffmpeg_dir = bin_dir.parent
                        if ffmpeg_dir != extract_dir:
                            shutil.move(str(ffmpeg_dir), str(FFMPEG_DIR))
                            break
                else:
                    raise Exception("FFmpeg.exe not found in archive")
            else:
                shutil.move(str(src), str(FFMPEG_DIR))

            shutil.rmtree(extract_dir, ignore_errors=True)

        if FFMPEG_BIN.exists():
            _download_progress = {"status": "complete", "percent": 100, "message": "FFmpegのセットアップが完了しました"}
        else:
            _download_progress = {"status": "error", "percent": 0, "message": "展開後FFmpegが見つかりません"}

    except Exception as e:
        _download_progress = {"status": "error", "percent": 0, "message": f"展開失敗: {str(e)}"}


def _copy_ffmpeg_dir(src: Path):
    global _download_progress
    try:
        TOOLS_DIR.mkdir(parents=True, exist_ok=True)
        if FFMPEG_DIR.exists():
            shutil.rmtree(FFMPEG_DIR, ignore_errors=True)

        # Find the bin directory with ffmpeg.exe
        ffmpeg_exe = None
        for root, _, files in os.walk(str(src)):
            if "ffmpeg.exe" in files:
                ffmpeg_exe = Path(root) / "ffmpeg.exe"
                break

        if ffmpeg_exe:
            ffmpeg_bin_dir = ffmpeg_exe.parent
            ffmpeg_root = ffmpeg_bin_dir.parent
            shutil.copytree(str(ffmpeg_root), str(FFMPEG_DIR))
            _download_progress = {"status": "complete", "percent": 100, "message": "FFmpegのセットアップが完了しました"}
        else:
            _download_progress = {"status": "error", "percent": 0, "message": "指定ディレクトリにffmpeg.exeが見つかりません"}
    except Exception as e:
        _download_progress = {"status": "error", "percent": 0, "message": f"コピー失敗: {str(e)}"}


def check_ffmpeg() -> dict:
    path = get_ffmpeg_path()
    version = None
    if path:
        try:
            result = subprocess.run([path, "-version"], capture_output=True, text=True, timeout=10)
            if result.returncode == 0:
                lines = result.stdout.split("\n")
                if lines:
                    version = lines[0].split("version")[-1].strip().split()[0] if "version" in lines[0] else lines[0].strip()
        except Exception:
            pass
    return {"name": "FFmpeg", "installed": path is not None, "version": version, "path": path}


def check_ollama() -> dict:
    path = find_executable("ollama")
    version = None
    if path:
        try:
            result = subprocess.run([path, "--version"], capture_output=True, text=True, timeout=10)
            if result.returncode == 0:
                version = result.stdout.strip().split()[-1] if result.stdout.strip() else None
        except Exception:
            pass
    return {"name": "Ollama (LLM)", "installed": path is not None, "version": version, "path": path}


def check_voicevox() -> dict:
    path = find_executable("VOICEVOX") or find_executable("run")
    voicevox_paths = [
        r"C:\VOICEVOX",
        r"C:\Program Files\VOICEVOX",
        os.path.expanduser(r"~\AppData\Local\VOICEVOX"),
    ]
    for p in voicevox_paths:
        if os.path.isdir(p):
            path = p
            break
    return {"name": "VOICEVOX (TTS)", "installed": path is not None, "version": None, "path": path}


def check_blender() -> dict:
    path = find_executable("blender")
    version = None
    if path:
        try:
            result = subprocess.run([path, "--version"], capture_output=True, text=True, timeout=10)
            if result.returncode == 0:
                lines = result.stdout.split("\n")
                if lines:
                    version = lines[0].strip().split()[-1] if lines[0].strip() else None
        except Exception:
            pass
    return {"name": "Blender", "installed": path is not None, "version": version, "path": path}


def check_all_tools() -> list[dict]:
    return [check_ffmpeg(), check_blender(), check_piper(), check_ollama(), check_voicevox(), check_comfyui(), check_musicgen()]


# ─── Blender ───

def _find_blender_in_foundation() -> str | None:
    """Dynamically scan Blender Foundation directory for any version."""
    foundation = r"C:\Program Files\Blender Foundation"
    if not os.path.isdir(foundation):
        return None
    for entry in sorted(os.listdir(foundation), reverse=True):
        if entry.lower().startswith("blender"):
            candidate = os.path.join(foundation, entry, "blender.exe")
            if os.path.exists(candidate):
                return candidate
    return None


def get_blender_path() -> str | None:
    config_path = _get_config_blender_path()
    if config_path and os.path.exists(config_path):
        return config_path
    dynamic = _find_blender_in_foundation()
    if dynamic:
        return dynamic
    return find_executable("blender") or _find_in_paths("blender.exe", BLENDER_COMMON_PATHS)


def _get_config_blender_path() -> str | None:
    try:
        from .config import get_blender_path_config
        p = get_blender_path_config()
        if p and os.path.exists(p):
            return p
    except Exception:
        pass
    return None


def validate_blender_path(path: str) -> dict:
    """Validate a blender.exe path and return version info."""
    if not os.path.exists(path):
        return {"valid": False, "error": "ファイルが見つかりません"}
    try:
        result = subprocess.run([path, "--version"], capture_output=True, timeout=15)
        stdout = result.stdout.decode("utf-8", errors="replace") if result.stdout else ""
        if result.returncode == 0 and stdout:
            version = stdout.strip().split("\n")[0].strip()
            return {"valid": True, "version": version}
        return {"valid": False, "error": "実行できません"}
    except Exception as e:
        return {"valid": False, "error": str(e)}


def check_blender() -> dict:
    path = get_blender_path()
    version = None
    if path:
        try:
            result = subprocess.run([path, "--version"], capture_output=True, timeout=15)
            stdout = result.stdout.decode("utf-8", errors="replace") if result.stdout else ""
            if stdout:
                version = stdout.strip().split("\n")[0].strip().split()[-1] if stdout.strip() else None
        except Exception:
            pass
    return {"name": "Blender", "installed": path is not None, "version": version, "path": path}


def _find_in_paths(exe_name: str, dirs: list[str]) -> str | None:
    for d in dirs:
        if os.path.isdir(d):
            for root, _, files in os.walk(d):
                for f in files:
                    if f.lower() == exe_name.lower():
                        return os.path.join(root, f)
                break
    return None


# ─── Piper TTS ───

def get_piper_progress() -> dict:
    return dict(_piper_progress)


def check_piper() -> dict:
    installed = PIPER_EXE.exists()
    models = list(PIPER_MODEL_DIR.glob("*.onnx")) if PIPER_MODEL_DIR.exists() else []
    return {
        "name": "Piper (TTS)",
        "installed": installed and len(models) > 0,
        "version": "piper" if installed else None,
        "path": str(PIPER_EXE) if installed else None,
        "models": [m.name for m in models],
    }


def get_piper_progress() -> dict:
    from .installer import get_install_progress
    p = get_install_progress()
    if p.get("tool") == "piper":
        return p
    return dict(_piper_progress)


def download_piper():
    from .installer import install_piper_async
    install_piper_async()


# ─── ComfyUI ───

def check_comfyui() -> dict:
    for p in COMFYUI_COMMON_PATHS:
        if os.path.isdir(p):
            return {"name": "ComfyUI", "installed": True, "version": None, "path": p}
    return {"name": "ComfyUI (画像生成)", "installed": False, "version": None, "path": None}


# ─── MusicGen ───

def check_musicgen() -> dict:
    try:
        import audiocraft
        return {"name": "MusicGen (BGM)", "installed": True, "version": getattr(audiocraft, "__version__", "installed"), "path": None}
    except ImportError:
        return {"name": "MusicGen (BGM)", "installed": False, "version": None, "path": None}


# ─── Font Utilities ───

def get_font_path() -> str:
    """Get the best available Japanese font path for FFmpeg."""
    if NOTO_FONT.exists():
        return str(NOTO_FONT).replace("\\", "/")
    if IPA_FONT.exists():
        return str(IPA_FONT).replace("\\", "/")

    # System fonts
    candidates = [
        r"C:\Windows\Fonts\meiryo.ttc",
        r"C:\Windows\Fonts\msgothic.ttc",
        r"C:\Windows\Fonts\msmincho.ttc",
        r"C:\Windows\Fonts\yugothib.ttc",
        r"C:\Windows\Fonts\yugothic.ttf",
        r"C:\Windows\Fonts\arial.ttf",
    ]
    for p in candidates:
        if os.path.exists(p):
            return p.replace("\\", "/")
    return ""


def download_noto_font():
    """Download Noto Sans JP font for fallback."""
    FONTS_DIR.mkdir(parents=True, exist_ok=True)
    if NOTO_FONT.exists():
        return

    url = "https://github.com/googlefonts/noto-cjk/releases/download/Sans2.004/03_NotoSansCJKjp.zip"
    try:
        tmp = FONTS_DIR / "_noto.zip"
        urllib.request.urlretrieve(url, str(tmp))
        with zipfile.ZipFile(tmp, "r") as zf:
            for name in zf.namelist():
                if "Regular" in name and name.endswith(".ttf") and "OTC" not in name:
                    zf.extract(name, FONTS_DIR)
                    extracted = FONTS_DIR / name
                    if extracted.exists():
                        shutil.move(str(extracted), str(NOTO_FONT))
                    break
        try:
            os.unlink(str(tmp))
        except Exception:
            pass
    except Exception:
        pass
