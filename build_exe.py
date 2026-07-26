#!/usr/bin/env python3
"""
Build Short Video Maker as a standalone Windows .exe application.
With console visible for debugging startup issues.
"""

import subprocess
import sys
import os
import shutil
from pathlib import Path

PROJECT_DIR = Path(__file__).parent


def find_npm() -> str | None:
    candidates = [
        os.path.expandvars(r"%ProgramFiles%\nodejs\npm.cmd"),
        os.path.expandvars(r"%ProgramFiles(x86)%\nodejs\npm.cmd"),
        r"C:\Program Files\nodejs\npm.cmd",
    ]
    for p in candidates:
        if os.path.exists(p):
            return p
    for path_dir in os.environ.get("PATH", "").split(os.pathsep):
        exe = os.path.join(path_dir, "npm.cmd")
        if os.path.exists(exe):
            return exe
    return None


def main():
    print("=== Short Video Maker .exe Build (Debug Console) ===\n")

    npm_cmd = find_npm()
    dist_dir = PROJECT_DIR / "dist"

    if npm_cmd:
        print("[1/3] Building React frontend...")
        # Remove old exe if it exists (prevents vite from failing on permission)
        old_exe = dist_dir / "ShortVideoMaker.exe"
        if old_exe.exists():
            try:
                old_exe.unlink()
            except Exception:
                print("      Warning: Could not remove old exe, skipping.")
        subprocess.run([npm_cmd, "run", "build"], cwd=str(PROJECT_DIR), shell=True)
    else:
        print("[1/3] npm not found. Using existing dist/.")

    if not (dist_dir / "index.html").exists():
        print("\nERROR: dist/index.html not found. Run: npm run build")
        sys.exit(1)

    print("\n[2/3] Building .exe (console mode for debugging)...")

    # Clean
    for d in [PROJECT_DIR / "build_exe"]:
        if d.exists():
            shutil.rmtree(d, ignore_errors=True)
    spec = PROJECT_DIR / "ShortVideoMaker.spec"
    if spec.exists():
        spec.unlink()

    sep = ";" if sys.platform == "win32" else ":"

    cmd = [
        sys.executable, "-m", "PyInstaller",
        "--onefile",
        "--console",
        "--name", "ShortVideoMaker",
        "--distpath", str(PROJECT_DIR / "dist_exe"),
        "--workpath", str(PROJECT_DIR / "build_exe"),
        "--add-data", f"dist{sep}dist",
        "--add-data", f"public{sep}public",
        "--collect-all", "fastapi",
        "--collect-all", "uvicorn",
        "--collect-all", "starlette",
        "--hidden-import", "aiosqlite",
        "--hidden-import", "websockets",
        "--hidden-import", "aiofiles",
        "--hidden-import", "psutil",
        "--hidden-import", "python_multipart",
        "--hidden-import", "pydantic",
        "--hidden-import", "webview",
        "--hidden-import", "backend",
        "--hidden-import", "backend.main",
        "--hidden-import", "backend.database",
        "--hidden-import", "backend.workspace",
        "--hidden-import", "backend.models",
        "--hidden-import", "backend.websocket",
        "--hidden-import", "backend.tools",
        "--hidden-import", "backend.video",
        "--hidden-import", "backend.engines",
        "--hidden-import", "backend.engines.tts",
        "--hidden-import", "backend.engines.animation",
        "--hidden-import", "backend.engines.templates",
        "--hidden-import", "backend.engines.rigify",
        "--hidden-import", "backend.engines.cropper",
        "--hidden-import", "backend.engines.encoder",
        "--hidden-import", "backend.engines.multiformat",
        "--hidden-import", "backend.engines.music",
        "--hidden-import", "backend.engines.whisper",
        "--hidden-import", "backend.engines.mailer",
        "--hidden-import", "backend.engines.memory",
        "--hidden-import", "backend.engines.compiler",
        "--hidden-import", "backend.engines.comfyui",
        "--clean",
        "desktop.py",
    ]

    result = subprocess.run(cmd, cwd=str(PROJECT_DIR))
    if result.returncode != 0:
        print("\nBuild failed. Check errors above.")
        sys.exit(1)

    exe_path = PROJECT_DIR / "dist_exe" / "ShortVideoMaker.exe"
    print(f"\n[3/3] Build complete!")
    if exe_path.exists():
        size_mb = exe_path.stat().st_size / (1024 * 1024)
        print(f"  Output: {exe_path}")
        print(f"  Size: {size_mb:.1f} MB")
    print("\nRun ShortVideoMaker.exe (console will show any errors)")


if __name__ == "__main__":
    main()
