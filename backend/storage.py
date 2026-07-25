import os
import shutil
import zipfile
import subprocess
import psutil
from pathlib import Path
from datetime import datetime, timezone, timedelta
from .tools import get_ffmpeg_path
from .config import load_config

OUTPUT_DIR = Path(__file__).parent.parent / "output"


def get_storage_status() -> dict:
    """Get comprehensive storage status."""
    config = load_config()

    # Disk usage
    disk = psutil.disk_usage(str(OUTPUT_DIR) if OUTPUT_DIR.exists() else "C:\\")
    free_percent = round(disk.free / disk.total * 100, 1)

    # Output directory size
    output_size = _get_dir_size(OUTPUT_DIR) if OUTPUT_DIR.exists() else 0

    # Per-workspace sizes
    workspace_sizes = {}
    if OUTPUT_DIR.exists():
        for ws_dir in OUTPUT_DIR.iterdir():
            if ws_dir.is_dir():
                workspace_sizes[ws_dir.name] = _get_dir_size(ws_dir)

    # Top consumers
    top_ws = sorted(workspace_sizes.items(), key=lambda x: x[1], reverse=True)[:3]

    # Warning levels
    warning_level = "normal"
    if free_percent < 5:
        warning_level = "critical"
    elif free_percent < 10:
        warning_level = "warning"

    return {
        "disk_total_gb": round(disk.total / (1024**3), 1),
        "disk_used_gb": round(disk.used / (1024**3), 1),
        "disk_free_gb": round(disk.free / (1024**3), 1),
        "disk_free_percent": free_percent,
        "output_size_gb": round(output_size / (1024**3), 2),
        "workspace_sizes": {k: round(v / (1024**2), 1) for k, v in workspace_sizes.items()},
        "top_consumers": [(name, round(size / (1024**2), 1)) for name, size in top_ws],
        "warning_level": warning_level,
        "checked_at": datetime.now(timezone.utc).isoformat(),
    }


async def compress_videos(max_size_mb: int = 100) -> dict:
    """Compress video files larger than max_size_mb."""
    ffmpeg = get_ffmpeg_path()
    if not ffmpeg:
        return {"compressed": 0, "error": "FFmpeg not found"}

    compressed = 0
    archive_dir = OUTPUT_DIR / "archive"
    archive_dir.mkdir(parents=True, exist_ok=True)

    for mp4_file in OUTPUT_DIR.rglob("*.mp4"):
        if "archive" in str(mp4_file):
            continue

        size_mb = mp4_file.stat().st_size / (1024**2)
        if size_mb < max_size_mb:
            continue

        try:
            # Compress with lower bitrate
            temp_output = mp4_file.with_suffix(".compressed.mp4")
            result = subprocess.run(
                [ffmpeg, "-i", str(mp4_file),
                 "-c:v", "libx264", "-preset", "ultrafast", "-crf", "28",
                 "-b:v", "500k", "-c:a", "aac", "-b:a", "64k",
                 "-movflags", "+faststart", "-y", str(temp_output)],
                capture_output=True, timeout=120,
            )

            if result.returncode == 0 and temp_output.exists():
                # Move original to archive
                archive_path = archive_dir / mp4_file.relative_to(OUTPUT_DIR)
                archive_path.parent.mkdir(parents=True, exist_ok=True)
                shutil.move(str(mp4_file), str(archive_path))
                # Replace with compressed
                shutil.move(str(temp_output), str(mp4_file))
                compressed += 1
            elif temp_output.exists():
                try:
                    os.unlink(str(temp_output))
                except Exception:
                    pass

        except Exception:
            continue

    return {"compressed": compressed, "archive_dir": str(archive_dir)}


async def archive_old_videos(retention_days: int = 30) -> dict:
    """Archive videos older than retention_days."""
    config = load_config()
    retention = config.get("storage_retention_days", retention_days)

    archive_dir = OUTPUT_DIR / "archives"
    archive_dir.mkdir(parents=True, exist_ok=True)

    cutoff = datetime.now() - timedelta(days=retention)
    archived = 0

    for ws_dir in OUTPUT_DIR.iterdir():
        if not ws_dir.is_dir() or ws_dir.name in ("archive", "archives"):
            continue

        old_files = []
        for mp4 in ws_dir.rglob("*.mp4"):
            mtime = datetime.fromtimestamp(mp4.stat().st_mtime)
            if mtime < cutoff:
                old_files.append(mp4)

        if old_files:
            zip_name = archive_dir / f"{ws_dir.name}_{datetime.now().strftime('%Y%m%d')}.zip"
            with zipfile.ZipFile(zip_name, "w", zipfile.ZIP_DEFLATED) as zf:
                for f in old_files:
                    zf.write(f, f.relative_to(ws_dir))
                    try:
                        os.unlink(str(f))
                    except Exception:
                        pass
            archived += len(old_files)

    return {"archived": archived, "retention_days": retention}


def cleanup_empty_dirs() -> int:
    """Remove empty directories in output folder."""
    removed = 0
    if not OUTPUT_DIR.exists():
        return 0

    for root, dirs, files in os.walk(str(OUTPUT_DIR), topdown=False):
        if root == str(OUTPUT_DIR):
            continue
        if not dirs and not files:
            try:
                os.rmdir(root)
                removed += 1
            except Exception:
                pass
    return removed


def _get_dir_size(path: Path) -> int:
    total = 0
    try:
        for entry in path.rglob("*"):
            if entry.is_file():
                total += entry.stat().st_size
    except Exception:
        pass
    return total
