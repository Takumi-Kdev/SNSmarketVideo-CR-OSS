import subprocess
import os
import sys
import zipfile
import urllib.request
import tempfile
import shutil
import threading
import importlib
from pathlib import Path
from .tools import PIPER_DIR, PIPER_EXE, PIPER_MODEL_DIR, TOOLS_DIR

_progress = {"tool": "", "status": "idle", "percent": 0, "message": ""}


def get_install_progress() -> dict:
    return dict(_progress)


async def broadcast_progress(ws_send, message: dict):
    try:
        await ws_send(message)
    except Exception:
        pass


def install_piper_sync():
    """Synchronous Piper installation. Runs in background thread."""
    global _progress
    _progress = {"tool": "piper", "status": "downloading", "percent": 0, "message": "Piperバイナリをダウンロード中..."}

    try:
        PIPER_DIR.mkdir(parents=True, exist_ok=True)
        PIPER_MODEL_DIR.mkdir(parents=True, exist_ok=True)

        piper_url = "https://github.com/rhasspy/piper/releases/latest/download/piper_windows_amd64.zip"
        tmp_zip = PIPER_DIR / "_piper.zip"

        urllib.request.urlretrieve(piper_url, str(tmp_zip))

        _progress = {"tool": "piper", "status": "extracting", "percent": 40, "message": "アーカイブを展開中..."}

        extract_dir = tempfile.mkdtemp(prefix="piper_extract_")
        with zipfile.ZipFile(tmp_zip, "r") as zf:
            zf.extractall(extract_dir)

        found_exe = False
        for root, _, files in os.walk(extract_dir):
            for f in files:
                src = os.path.join(root, f)
                dst = PIPER_DIR / f
                shutil.copy2(src, str(dst))
                if f.lower() == "piper.exe":
                    found_exe = True

        shutil.rmtree(extract_dir, ignore_errors=True)
        try:
            os.unlink(str(tmp_zip))
        except Exception:
            pass

        if found_exe and PIPER_EXE.exists():
            _install_piper_models()
        else:
            _progress = {"tool": "piper", "status": "error", "percent": 0, "message": "piper.exeが見つかりませんでした"}

    except Exception as e:
        _progress = {"tool": "piper", "status": "error", "percent": 0, "message": f"ダウンロード失敗: {str(e)}"}

    _check_piper_final()


def _install_piper_models():
    global _progress
    _progress = {"tool": "piper", "status": "downloading_model", "percent": 60, "message": "日本語音声モデルをダウンロード中..."}

    model_files = [
        ("ja_JP-ryoko-low.onnx", "https://huggingface.co/rhasspy/piper-voices/resolve/main/ja/ja_JP/ryoko/low/ja_JP-ryoko-low.onnx"),
        # Fallback URLs
        ("ja_JP-ryoko-low.onnx", "https://huggingface.co/rhasspy/piper-voices/resolve/main/ja/ja_JP/ryoko/medium/ja_JP-ryoko-medium.onnx"),
    ]

    downloaded = False
    for fname, url in model_files:
        try:
            dst = PIPER_MODEL_DIR / fname.split("/")[-1] if "/" in fname else PIPER_MODEL_DIR / fname
            if dst.exists():
                downloaded = True
                continue
            # Create a request with a proper User-Agent
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=60) as resp:
                with open(dst, "wb") as f:
                    f.write(resp.read())
            downloaded = True
            # Also download .json config
            json_url = url + ".json"
            json_dst = PIPER_MODEL_DIR / (dst.name + ".json")
            if not json_dst.exists():
                try:
                    req2 = urllib.request.Request(json_url, headers={"User-Agent": "Mozilla/5.0"})
                    with urllib.request.urlopen(req2, timeout=30) as resp2:
                        with open(json_dst, "wb") as f2:
                            f2.write(resp2.read())
                except Exception:
                    pass
            break
        except Exception as e:
            _progress = {"tool": "piper", "status": "warning", "percent": 80, "message": f"モデルDL試行中: {str(e)[:50]}"}

    _progress = {"tool": "piper", "status": "extracting", "percent": 90, "message": "インストール完了チェック中..."}


def _check_piper_final():
    global _progress
    if PIPER_EXE.exists():
        models = list(PIPER_MODEL_DIR.glob("*.onnx")) if PIPER_MODEL_DIR.exists() else []
        if models:
            _progress = {"tool": "piper", "status": "complete", "percent": 100, "message": f"Piperインストール完了 (モデル: {len(models)}個)"}
        else:
            _progress = {"tool": "piper", "status": "complete_no_model", "percent": 90, "message": "Piper本体完了。音声モデルは手動でDLしてください"}
    else:
        _progress = {"tool": "piper", "status": "error", "percent": 0, "message": "Piper.exeが見つかりません"}


def install_piper_async():
    thread = threading.Thread(target=install_piper_sync, daemon=True)
    thread.start()


# ─── MusicGen ───

def install_musicgen_sync():
    global _progress
    _progress = {"tool": "musicgen", "status": "installing", "percent": 10, "message": "audiocraftをインストール中..."}

    python_exe = sys.executable

    def run_pip(args: list[str]) -> tuple[bool, str]:
        try:
            result = subprocess.run(
                [python_exe, "-m", "pip"] + args,
                capture_output=True, timeout=600,
            )
            stdout = result.stdout.decode("utf-8", errors="replace") if result.stdout else ""
            stderr = result.stderr.decode("utf-8", errors="replace") if result.stderr else ""
            combined = stdout + "\n" + stderr
            return result.returncode == 0, combined
        except subprocess.TimeoutExpired:
            return False, "タイムアウト"
        except Exception as e:
            return False, str(e)

    # Try standard install
    ok, output = run_pip(["install", "audiocraft", "--no-deps"])
    _progress["percent"] = 30

    if not ok:
        ok2, output2 = run_pip(["install", "audiocraft"])
        output += "\n" + output2
        _progress["percent"] = 50
        if not ok2:
            # Try with --user
            ok3, output3 = run_pip(["install", "--user", "audiocraft"])
            output += "\n" + output3
            _progress["percent"] = 70
            ok = ok3

    # Install torch separately if needed
    _progress["percent"] = 80
    try:
        import torch
    except ImportError:
        run_pip(["install", "torch", "--index-url", "https://download.pytorch.org/whl/cpu"])

    _progress["percent"] = 90

    # Verify
    try:
        importlib.import_module("audiocraft")
        _progress = {"tool": "musicgen", "status": "complete", "percent": 100, "message": "MusicGenインストール完了"}
    except ImportError:
        vc_msg = ""
        if "Microsoft Visual C++" in output or "build tools" in output.lower():
            vc_msg = " Visual Studio Build Toolsが必要な可能性があります: https://visualstudio.microsoft.com/downloads/#build-tools-for-visual-studio-2022"
        _progress = {
            "tool": "musicgen",
            "status": "error",
            "percent": 0,
            "message": f"インストール失敗。手動で pip install audiocraft を実行してください。{vc_msg}",
        }


def install_musicgen_async():
    thread = threading.Thread(target=install_musicgen_sync, daemon=True)
    thread.start()
