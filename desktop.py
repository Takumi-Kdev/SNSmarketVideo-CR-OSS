#!/usr/bin/env python3
"""
Short Video Maker - Windows Desktop Launcher
"""

import sys
import os
import time
import threading
from pathlib import Path


def _get_base_dir() -> Path:
    """Get the application base directory (handles PyInstaller)."""
    if getattr(sys, 'frozen', False):
        # Running as PyInstaller exe
        exe_dir = Path(sys.executable).parent
    else:
        exe_dir = Path(__file__).parent
    return exe_dir


def _get_data_dir() -> Path:
    """Get data directory for DB, config, etc."""
    base = _get_base_dir()
    # Use AppData for persistent data (not temp dir from PyInstaller)
    appdata = Path(os.environ.get("APPDATA", str(Path.home() / "AppData" / "Roaming")))
    data_dir = appdata / "ShortVideoMaker"
    data_dir.mkdir(parents=True, exist_ok=True)
    return data_dir


def _get_tools_dir() -> Path:
    """Get tools directory (FFmpeg, Piper, etc.)."""
    base = _get_base_dir()
    tools = base / "tools"
    if tools.exists():
        return tools
    # Fallback to project dir
    project = base.parent if base.name == "dist_exe" else base
    return project / "tools"


PROJECT_DIR = _get_base_dir()
BASE_DIR = PROJECT_DIR
if getattr(sys, 'frozen', False):
    BASE_DIR = Path(sys._MEIPASS)

sys.path.insert(0, str(PROJECT_DIR))
sys.path.insert(0, str(BASE_DIR))

# Set APP_DATA_DIR to persistent location, not temp
os.environ["APP_DATA_DIR"] = str(_get_data_dir())

HOST = "127.0.0.1"
PORT = 8899


def start_server():
    import uvicorn
    uvicorn.run(
        "backend.main:app",
        host=HOST,
        port=PORT,
        log_level="warning",
        reload=False,
    )


def main():
    print(f"Starting Short Video Maker...")
    print(f"  Base dir: {PROJECT_DIR}")
    print(f"  Data dir: {os.environ['APP_DATA_DIR']}")
    print(f"  Tools dir: {_get_tools_dir()}")

    server_thread = threading.Thread(target=start_server, daemon=True)
    server_thread.start()

    import urllib.request
    for i in range(30):
        try:
            urllib.request.urlopen(f"http://{HOST}:{PORT}/api/health", timeout=1)
            print("Server started.")
            break
        except Exception:
            time.sleep(0.3)
    else:
        print("ERROR: Server failed to start!")
        input("Press Enter to exit...")
        sys.exit(1)

    url = f"http://{HOST}:{PORT}"

    try:
        import webview
        dist_exists = (BASE_DIR / "dist" / "index.html").exists()
        target_url = url if dist_exists else f"{url}/mobile"

        window = webview.create_window(
            title="Short Video Maker",
            url=target_url,
            width=1280,
            height=800,
            min_size=(800, 600),
            resizable=True,
        )
        webview.start(debug=False)
    except Exception as e:
        print(f"pywebview error: {e}")
        import webbrowser
        print("Opening in browser...")
        webbrowser.open(url)
        print(f"Access: {url}")
        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
