#!/usr/bin/env python3
"""
Short Video Maker - Launcher
Starts the backend server and optionally opens the browser.
"""

import os
import sys
import subprocess
import webbrowser
from pathlib import Path

# Add project root to path
PROJECT_DIR = Path(__file__).parent
sys.path.insert(0, str(PROJECT_DIR))

os.environ["APP_DATA_DIR"] = str(PROJECT_DIR / "data")

if __name__ == "__main__":
    import uvicorn

    host = os.environ.get("HOST", "0.0.0.0")
    port = int(os.environ.get("PORT", "8899"))

    print("=" * 50)
    print("  Short Video Maker v1.7.0")
    print("  SNS Marketing Video Creator")
    print("=" * 50)
    print(f"  Backend: http://{host}:{port}")
    print(f"  Mobile:  http://<PC-IP>:{port}/mobile")
    print("=" * 50)

    # Check if frontend is built
    dist_dir = PROJECT_DIR / "dist"
    if not dist_dir.exists() or not (dist_dir / "index.html").exists():
        print("[INFO] フロントエンドが未ビルドです。デスクトップUIにはVite開発サーバーを使用してください。")
        print(f"[INFO] モバイル同期ページ: http://<PCのIP>:{port}/mobile")
    else:
        print(f"[INFO] デスクトップUI: http://localhost:{port}")
        print(f"[INFO] モバイル同期: http://<PCのIP>:{port}/mobile")

    # Open browser
    if os.environ.get("NO_BROWSER") != "1":
        url = f"http://localhost:{port}"
        if dist_dir.exists():
            webbrowser.open(url)
        else:
            webbrowser.open(f"{url}/mobile")

    uvicorn.run(
        "backend.main:app",
        host=host,
        port=port,
        reload=False,
        log_level="info",
    )
