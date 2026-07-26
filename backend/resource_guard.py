import psutil
import os
from pathlib import Path
from .websocket import manager as ws_manager


GPU_SEMAPHORE = None  # Lazily initialized as asyncio.Semaphore(1)


def get_gpu_semaphore():
    import asyncio
    global GPU_SEMAPHORE
    if GPU_SEMAPHORE is None:
        GPU_SEMAPHORE = asyncio.Semaphore(1)
    return GPU_SEMAPHORE


def check_resources(
    required_disk_gb: float = 2.0,
    required_memory_gb: float = 8.0,
    required_vram_gb: float = 4.0,
    output_dir: str = "output",
) -> dict:
    """Pre-flight resource check before video generation."""
    issues = []
    warnings = []

    # Disk check
    try:
        disk = psutil.disk_usage(output_dir if os.path.exists(output_dir) else "C:\\")
        free_gb = disk.free / (1024 ** 3)
        if free_gb < required_disk_gb / 2:
            issues.append(f"ディスク空き容量不足: {free_gb:.1f}GB (最低{required_disk_gb}GB必要)")
        elif free_gb < required_disk_gb:
            warnings.append(f"ディスク空き容量が少なめ: {free_gb:.1f}GB")
    except Exception:
        warnings.append("ディスク容量を確認できません")

    # Memory check
    try:
        mem = psutil.virtual_memory()
        free_gb = mem.available / (1024 ** 3)
        if free_gb < required_memory_gb:
            issues.append(f"メモリ空き不足: {free_gb:.1f}GB (最低{required_memory_gb}GB必要)")
        elif free_gb < required_memory_gb * 1.5:
            warnings.append(f"メモリ空きが少なめ: {free_gb:.1f}GB")
    except Exception:
        warnings.append("メモリ使用量を確認できません")

    # GPU VRAM check (via system tools)
    gpu_ok = True
    try:
        result = __import__("subprocess").run(
            ["wmic", "path", "Win32_VideoController", "get", "AdapterRAM", "/format:csv"],
            capture_output=True, timeout=5,
        )
        stdout = result.stdout.decode("utf-8", errors="replace") if result.stdout else ""
        for line in stdout.split("\n"):
            parts = line.split(",")
            if len(parts) >= 2:
                try:
                    ram_bytes = int(parts[-1].strip())
                    vram_gb = ram_bytes / (1024 ** 3)
                    if vram_gb < required_vram_gb:
                        warnings.append(f"GPU VRAMが少ない: {vram_gb:.1f}GB (推奨{required_vram_gb}GB)")
                    break
                except ValueError:
                    pass
    except Exception:
        pass

    return {
        "ok": len(issues) == 0,
        "issues": issues,
        "warnings": warnings,
        "can_proceed": len(issues) == 0,
    }


async def broadcast_resource_warning(workspace_id: str, check: dict):
    if check.get("warnings"):
        for w in check["warnings"]:
            await ws_manager.broadcast({
                "type": "warning", "workspace_id": workspace_id,
                "message": f"リソース警告: {w}",
            })
    if check.get("issues"):
        for i in check["issues"]:
            await ws_manager.broadcast({
                "type": "error", "workspace_id": workspace_id,
                "message": f"リソース不足: {i}",
            })


def select_encoder(video_duration: float, has_gpu: bool = True) -> str:
    """Auto-select best encoder based on video characteristics."""
    if has_gpu and video_duration > 300:  # 5min+ -> GPU
        return "h264_amf"
    if video_duration < 30:  # <30s -> CPU for quality
        return "libx264"
    return "h264_amf" if has_gpu else "libx264"


def auto_cleanup_cache(max_age_hours: int = 72):
    """Clean up old files to free resources."""
    import time
    from pathlib import Path
    output_dir = Path(__file__).parent.parent / "output"
    if not output_dir.exists():
        return

    cutoff = time.time() - max_age_hours * 3600
    cleaned = 0
    for mp4 in output_dir.rglob("*.mp4"):
        if "archive" in str(mp4):
            continue
        try:
            if mp4.stat().st_mtime < cutoff and mp4.stat().st_size < 1024 * 1024:  # <1MB temp files
                mp4.unlink()
                cleaned += 1
        except Exception:
            pass
    return cleaned
