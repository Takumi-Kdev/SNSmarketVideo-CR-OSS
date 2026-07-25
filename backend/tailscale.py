import subprocess
import os
import re
import time
from datetime import datetime, timezone


def get_tailscale_status() -> dict:
    """Check Tailscale connection status and return IP info."""
    result = {
        "installed": False,
        "connected": False,
        "ip": "",
        "dns_name": "",
        "last_check": datetime.now(timezone.utc).isoformat(),
        "error": None,
    }

    # Check if tailscale CLI exists
    tailscale_exe = _find_tailscale()
    if not tailscale_exe:
        result["error"] = "Tailscaleがインストールされていません"
        return result

    result["installed"] = True

    try:
        # Get Tailscale status
        r = subprocess.run([tailscale_exe, "status", "--json"], capture_output=True, timeout=10)
        if r.returncode == 0 and r.stdout:
            import json
            status = json.loads(r.stdout.decode("utf-8", errors="replace"))
            self_info = status.get("Self", {})
            result["connected"] = self_info.get("Online", False)
            ips = self_info.get("TailscaleIPs", [])
            if ips:
                result["ip"] = ips[0]
            result["dns_name"] = self_info.get("DNSName", "")
            result["hostname"] = self_info.get("HostName", "")
    except Exception as e:
        result["error"] = str(e)

    return result


def get_tailscale_url(port: int = 8899) -> str:
    """Get the Tailscale URL for remote access."""
    status = get_tailscale_status()
    if status["ip"]:
        return f"http://{status['ip']}:{port}"
    return ""


def _find_tailscale() -> str | None:
    """Find the tailscale executable."""
    candidates = [
        r"C:\Program Files\Tailscale\tailscale.exe",
        r"C:\Program Files (x86)\Tailscale\tailscale.exe",
        os.path.expanduser(r"~\AppData\Local\Tailscale\tailscale.exe"),
    ]

    for p in candidates:
        if os.path.exists(p):
            return p

    # Check PATH
    for path_dir in os.environ.get("PATH", "").split(os.pathsep):
        exe = os.path.join(path_dir, "tailscale.exe")
        if os.path.exists(exe):
            return exe

    try:
        result = subprocess.run(["where", "tailscale"], capture_output=True, text=True, timeout=5)
        if result.returncode == 0 and result.stdout.strip():
            return result.stdout.strip().split("\n")[0].strip()
    except Exception:
        pass

    return None


def check_tailscale_installed() -> bool:
    return _find_tailscale() is not None
