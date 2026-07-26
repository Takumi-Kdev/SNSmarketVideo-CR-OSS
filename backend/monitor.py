import asyncio
import time
import psutil
from datetime import datetime, timezone
from .websocket import manager as ws_manager

_start_time = time.time()
_task_history: list[dict] = []
_alert_thresholds = {
    "response_time_s": 3.0,
    "memory_percent": 85,
    "gpu_percent": 90,
    "queue_depth": 10,
}


def get_uptime_seconds() -> float:
    return time.time() - _start_time


def get_uptime_str() -> str:
    s = int(get_uptime_seconds())
    d, s = divmod(s, 86400)
    h, s = divmod(s, 3600)
    m, s = divmod(s, 60)
    return f"{d}d {h}h {m}m {s}s"


def record_task(task_type: str, duration: float, success: bool):
    _task_history.append({
        "type": task_type,
        "duration": round(duration, 2),
        "success": success,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    })
    if len(_task_history) > 500:
        _task_history[:] = _task_history[-500:]


def get_task_stats() -> dict:
    total = len(_task_history)
    if total == 0:
        return {"total": 0, "success_rate": 100, "avg_duration": 0, "error_rate": 0}

    success = sum(1 for t in _task_history if t["success"])
    avg = sum(t["duration"] for t in _task_history) / total

    recent = _task_history[-50:]
    recent_success = sum(1 for t in recent if t["success"]) / max(len(recent), 1)

    return {
        "total": total,
        "success_rate": round(success / total * 100, 1),
        "error_rate": round((total - success) / total * 100, 1),
        "avg_duration": round(avg, 2),
        "recent_success_rate": round(recent_success * 100, 1),
        "uptime": get_uptime_str(),
    }


async def anomaly_monitor(broadcast: bool = True):
    """Background anomaly detection (runs every 5 minutes)."""
    while True:
        await asyncio.sleep(300)
        alerts = []

        # Memory check
        mem = psutil.virtual_memory()
        if mem.percent > _alert_thresholds["memory_percent"]:
            alerts.append({
                "type": "high_memory",
                "message": f"メモリ使用率{mem.percent}% (閾値{_alert_thresholds['memory_percent']}%)",
                "action": "キャッシュをクリアして不要プロセスを終了します",
            })
            auto_cleanup_memory()

        # Queue depth check
        from .task_queue import get_task_queue
        tq = get_task_queue()
        total_queued = sum(q.qsize() for q in tq.queues.values())
        if total_queued > _alert_thresholds["queue_depth"]:
            alerts.append({
                "type": "queue_congestion",
                "message": f"キュー滞留: {total_queued}件 (閾値{_alert_thresholds['queue_depth']}件)",
                "action": "優先度を上げて処理を促進します",
            })

        # Health check
        try:
            start = time.perf_counter()
            import urllib.request
            urllib.request.urlopen("http://127.0.0.1:8899/api/health", timeout=3)
            rt = time.perf_counter() - start
            if rt > _alert_thresholds["response_time_s"]:
                alerts.append({
                    "type": "slow_response",
                    "message": f"応答遅延: {rt:.1f}s (閾値{_alert_thresholds['response_time_s']}s)",
                    "action": "システム負荷を確認してください",
                })
        except Exception:
            alerts.append({
                "type": "server_unreachable",
                "message": "サーバー応答なし",
                "action": "サーバー再起動を推奨",
            })

        if alerts and broadcast:
            await ws_manager.broadcast({
                "type": "anomaly_alert",
                "alerts": alerts,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            })

        # Log alerts
        for a in alerts:
            try:
                from .diagnostics import collect_error_log
                collect_error_log(a["type"], "anomaly_monitor", a["message"])
            except Exception:
                pass


def auto_cleanup_memory():
    """Free memory by clearing caches and killing orphan processes."""
    import gc
    gc.collect()

    # Clear performance metrics cache
    try:
        from ..performance import METRICS_FILE
        if METRICS_FILE.exists() and METRICS_FILE.stat().st_size > 1024 * 1024:  # >1MB
            METRICS_FILE.unlink()
    except Exception:
        pass

    # Kill orphan ffmpeg/blender processes
    for proc_name in ["ffmpeg", "ffprobe", "blender"]:
        for proc in psutil.process_iter(["pid", "name"]):
            try:
                if proc.info["name"] and proc_name in proc.info["name"].lower():
                    parent = psutil.Process(proc.info["pid"])
                    # Only kill if parent is no longer alive
                    try:
                        ppid = parent.ppid()
                        psutil.Process(ppid).is_running()
                    except (psutil.NoSuchProcess, psutil.AccessDenied):
                        parent.kill()
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                pass
