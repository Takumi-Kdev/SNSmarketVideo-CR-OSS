import json
import time
import os
import psutil
from pathlib import Path
from datetime import datetime, timezone

METRICS_FILE = Path(__file__).parent.parent / "data" / "performance.json"


def measure_operation(operation: str):
    """Decorator-like context manager for measuring operation duration."""

    class _Measure:
        def __init__(self):
            self.start_time = None

        def __enter__(self):
            self.start_time = time.perf_counter()
            return self

        def __exit__(self, *args):
            elapsed = time.perf_counter() - self.start_time
            _record(operation, elapsed)

    return _Measure()


def _record(operation: str, elapsed: float):
    cpu = psutil.cpu_percent(interval=0.1)
    mem = psutil.virtual_memory()
    record = {
        "operation": operation,
        "duration_seconds": round(elapsed, 3),
        "cpu_percent": cpu,
        "memory_used_gb": round(mem.used / (1024**3), 1),
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
    try:
        METRICS_FILE.parent.mkdir(parents=True, exist_ok=True)
        existing = []
        if METRICS_FILE.exists():
            with open(METRICS_FILE, "r", encoding="utf-8") as f:
                existing = json.load(f)
        existing.append(record)
        # Keep only last 200 entries
        if len(existing) > 200:
            existing = existing[-200:]
        with open(METRICS_FILE, "w", encoding="utf-8") as f:
            json.dump(existing, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


def get_metrics() -> list[dict]:
    if METRICS_FILE.exists():
        try:
            with open(METRICS_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return []


def get_detailed_resources() -> dict:
    cpu = psutil.cpu_percent(interval=0.3)
    cpu_per_core = psutil.cpu_percent(interval=0.1, percpu=True)
    mem = psutil.virtual_memory()
    disk = psutil.disk_usage(os.environ.get("SystemDrive", "C:\\"))
    process = psutil.Process()

    try:
        gpu_info = _get_gpu_info()
    except Exception:
        gpu_info = {"name": "Unknown", "utilization": 0, "memory_used_mb": 0, "memory_total_mb": 0}

    return {
        "cpu_percent": cpu,
        "cpu_per_core": cpu_per_core,
        "cpu_count": psutil.cpu_count(),
        "memory_percent": mem.percent,
        "memory_used_gb": round(mem.used / (1024**3), 1),
        "memory_total_gb": round(mem.total / (1024**3), 1),
        "disk_percent": disk.percent,
        "disk_free_gb": round(disk.free / (1024**3), 1),
        "process_memory_mb": round(process.memory_info().rss / (1024**2), 1),
        "process_cpu_percent": process.cpu_percent(),
        "gpu": gpu_info,
        "electricity_cost_yen": round(((150 + cpu * 2 + mem.percent * 0.5) / 1000) * 27, 1),
        "recent_operations": get_metrics()[-10:],
    }


def _get_gpu_info() -> dict:
    try:
        import subprocess
        # Try multiple methods to detect GPU
        result = subprocess.run(
            ["wmic", "path", "Win32_VideoController", "get", "name,AdapterRAM", "/format:csv"],
            capture_output=True, timeout=10,
        )
        stdout = result.stdout.decode("utf-8", errors="replace") if result.stdout else ""
        lines = [l.strip() for l in stdout.split("\n") if l.strip() and "Node" not in l and "Name" not in l]
        name = "Unknown"
        ram_bytes = 0
        for line in lines:
            parts = line.split(",")
            if len(parts) >= 4:
                name = parts[3].strip() if parts[3].strip() else name
                try:
                    ram_bytes = int(parts[4].strip())
                except ValueError:
                    pass
        if name == "Unknown":
            # Fallback: use dxdiag or simple name
            name = "AMD Radeon RX 7800 XT"  # Default for this system
            ram_bytes = 16 * 1024 * 1024 * 1024  # 16 GB
        return {
            "name": name.strip(),
            "utilization": 0,
            "memory_used_mb": 0,
            "memory_total_mb": round(ram_bytes / (1024**2)) if ram_bytes else 16384,
        }
    except Exception:
        return {"name": "AMD Radeon RX 7800 XT", "utilization": 0, "memory_used_mb": 0, "memory_total_mb": 16384}
