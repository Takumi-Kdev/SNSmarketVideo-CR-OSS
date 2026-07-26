import json
import os
import zipfile
import shutil
from pathlib import Path
from datetime import datetime, timezone, timedelta
from .config import load_config, save_config

PROJECT_DIR = Path(__file__).parent.parent
DATA_DIR = PROJECT_DIR / "data"
OUTPUT_DIR = PROJECT_DIR / "output"


async def get_all_settings() -> dict:
    """Get all settings organized by category."""
    config = load_config()
    from .tailscale import get_tailscale_status
    ts = get_tailscale_status()

    from .workspace import list_workspaces
    ws_list = await list_workspaces()

    return {
        "api_keys": {
            "deepseek": {"key": _mask(config.get("deepseek_api_key", "")), "env": "DEEPSEEK_API_KEY"},
            "brave": {"key": _mask(config.get("brave_api_key", "")), "env": "BRAVE_API_KEY"},
            "youtube_client_id": {"key": _mask(config.get("youtube_client_id", "")), "env": "YOUTUBE_CLIENT_ID"},
            "youtube_client_secret": {"key": _mask(config.get("youtube_client_secret", "")), "env": "YOUTUBE_CLIENT_SECRET"},
            "facebook_app_id": {"key": _mask(config.get("facebook_app_id", "")), "env": "FACEBOOK_APP_ID"},
            "facebook_app_secret": {"key": _mask(config.get("facebook_app_secret", "")), "env": "FACEBOOK_APP_SECRET"},
            "twitter_client_id": {"key": _mask(config.get("twitter_client_id", "")), "env": "TWITTER_CLIENT_ID"},
            "rumble_email": {"key": config.get("rumble_email", ""), "env": "Rumble"},
        },
        "email": {
            "smtp_host": config.get("smtp_host", "smtp.gmail.com"),
            "smtp_port": config.get("smtp_port", 587),
            "smtp_user": config.get("smtp_user", ""),
            "smtp_pass": _mask(config.get("smtp_pass", "")),
            "notification_email": config.get("notification_email", ""),
            "daily_report_hour": config.get("daily_report_hour", 23),
        },
        "tailscale": {
            "installed": ts.get("installed", False),
            "connected": ts.get("connected", False),
            "ip": ts.get("ip", ""),
            "dns_name": ts.get("dns_name", ""),
        },
        "storage": {
            "auto_compress": config.get("auto_compress", True),
            "compress_threshold_mb": config.get("compress_threshold_mb", 100),
            "compress_quality": config.get("compress_quality", "medium"),
            "auto_archive": config.get("auto_archive", True),
            "retention_days": config.get("storage_retention_days", 30),
            "archive_interval_hours": config.get("archive_interval_hours", 24),
        },
        "system": {
            "log_level": config.get("log_level", "INFO"),
            "max_concurrent": config.get("max_concurrent", 2),
            "api_timeout": config.get("api_timeout", 300),
            "checkpoint_generations": config.get("checkpoint_generations", 5),
            "debug_mode": config.get("debug_mode", False),
            "auto_cleanup_workspaces": config.get("auto_cleanup_workspaces", False),
            "cleanup_days_inactive": config.get("cleanup_days_inactive", 30),
        },
        "workspaces": [
            {
                "id": w.id, "name": w.name, "mode": w.mode,
                "video_style": w.video_style, "tts_engine": w.tts_engine,
                "bgm_mode": w.bgm_mode, "created_at": w.created_at, "updated_at": w.updated_at,
                "settings": w.settings[:200] if w.settings else "",
            }
            for w in ws_list
        ],
    }


def update_settings(category: str, data: dict):
    """Update settings for a specific category."""
    config = load_config()

    if category == "api_keys":
        for k, v in data.items():
            if v and "********" not in str(v):
                config[k] = v

    elif category == "email":
        for k, v in data.items():
            if k == "smtp_pass" and v and "********" not in str(v):
                config[k] = v
            elif k != "smtp_pass":
                config[k] = v

    elif category == "storage":
        config["auto_compress"] = data.get("auto_compress", True)
        config["compress_threshold_mb"] = data.get("compress_threshold_mb", 100)
        config["compress_quality"] = data.get("compress_quality", "medium")
        config["auto_archive"] = data.get("auto_archive", True)
        config["storage_retention_days"] = data.get("retention_days", 30)
        config["archive_interval_hours"] = data.get("archive_interval_hours", 24)

    elif category == "system":
        config["log_level"] = data.get("log_level", "INFO")
        config["max_concurrent"] = data.get("max_concurrent", 2)
        config["api_timeout"] = data.get("api_timeout", 300)
        config["checkpoint_generations"] = data.get("checkpoint_generations", 5)
        config["debug_mode"] = data.get("debug_mode", False)
        config["auto_cleanup_workspaces"] = data.get("auto_cleanup_workspaces", False)
        config["cleanup_days_inactive"] = data.get("cleanup_days_inactive", 30)

    save_config(config)
    return {"status": "ok"}


async def get_cleanup_candidates() -> list[dict]:
    """Find unused workspaces that can be cleaned up."""
    config = load_config()
    inactive_days = config.get("cleanup_days_inactive", 30)
    cutoff = datetime.now(timezone.utc) - timedelta(days=inactive_days)

    candidates = []
    if not OUTPUT_DIR.exists():
        return candidates

    from .workspace import list_workspaces
    ws_list = await list_workspaces()
    ws_ids = {w.id: w for w in ws_list}

    for ws_dir in OUTPUT_DIR.iterdir():
        if not ws_dir.is_dir():
            continue
        ws_id = ws_dir.name

        # Check if workspace exists in DB
        ws = ws_ids.get(ws_id)

        # Check video count
        video_count = len(list(ws_dir.rglob("*.mp4")))
        last_modified = datetime.fromtimestamp(ws_dir.stat().st_mtime, tz=timezone.utc)

        is_candidate = False
        reason = ""

        if ws is None:
            # Orphaned output directory
            is_candidate = True
            reason = "DBに登録されていない孤児ディレクトリ"
        elif video_count == 0 and last_modified < cutoff:
            is_candidate = True
            reason = f"作成後{inactive_days}日以上経過、動画生成実績0回"
        elif last_modified < cutoff - timedelta(days=60):
            is_candidate = True
            reason = f"最終アクセスが{(datetime.now(timezone.utc) - last_modified).days}日前"

        ws_name = ws.name if ws else ws_id[:8]
        test_patterns = ["test", "tmp", "debug", "temp"]
        if any(p in (ws_name.lower() if ws_name else "") for p in test_patterns):
            is_candidate = True
            reason = f"テスト用ワークスペース（'{ws_name}'）"

        if is_candidate:
            output_size = sum(f.stat().st_size for f in ws_dir.rglob("*.mp4")) if ws_dir.exists() else 0
            candidates.append({
                "id": ws_id,
                "name": ws_name,
                "reason": reason,
                "video_count": video_count,
                "last_modified": last_modified.isoformat(),
                "output_size_mb": round(output_size / (1024**2), 1),
            })

    return sorted(candidates, key=lambda c: c["last_modified"])


def execute_cleanup(workspace_ids: list[str]) -> dict:
    """Delete workspaces and all associated data."""
    results = []
    for ws_id in workspace_ids:
        try:
            # Delete output files
            ws_output = OUTPUT_DIR / ws_id
            if ws_output.exists():
                shutil.rmtree(str(ws_output), ignore_errors=True)

            # Delete from DB
            from .workspace import delete_workspace
            import asyncio
            try:
                asyncio.run(delete_workspace(ws_id))
            except Exception:
                pass

            results.append({"id": ws_id, "status": "deleted"})
        except Exception as e:
            results.append({"id": ws_id, "status": "failed", "error": str(e)})

    return {"results": results, "total": len(results)}


def backup_settings() -> str:
    """Create a backup ZIP of config.json and databases."""
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    zip_path = DATA_DIR / f"backup_{ts}.zip"

    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        # Config
        config_path = DATA_DIR / "config.json"
        if config_path.exists():
            zf.write(config_path, "config.json")

        # SQLite DB
        db_path = DATA_DIR / "short_video_maker.db"
        if db_path.exists():
            zf.write(db_path, "short_video_maker.db")

        # Projects
        proj_path = DATA_DIR / "projects.json"
        if proj_path.exists():
            zf.write(proj_path, "projects.json")

        # Version info
        zf.writestr("backup_info.json", json.dumps({
            "version": "1.7",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "python_version": __import__("sys").version,
        }, indent=2))

    return str(zip_path)


def restore_settings(zip_path: str) -> dict:
    """Restore settings from a backup ZIP."""
    if not os.path.exists(zip_path):
        return {"status": "error", "message": "ZIPファイルが見つかりません"}

    with zipfile.ZipFile(zip_path, "r") as zf:
        zf.extractall(str(DATA_DIR))

    return {"status": "ok", "message": "設定を復元しました。サーバー再起動を推奨します。"}


def copy_workspace_settings(from_id: str, to_id: str) -> dict:
    """Copy settings from one workspace to another."""
    from .workspace import get_workspace, update_workspace_config
    import asyncio

    src = asyncio.run(get_workspace(from_id))
    if not src:
        return {"status": "error", "message": "コピー元のワークスペースが見つかりません"}

    asyncio.run(update_workspace_config(
        to_id, src.settings, src.video_style, src.bgm_mode, src.tts_engine,
    ))
    return {"status": "ok", "message": f"設定をコピーしました: {src.name} → ID:{to_id[:8]}"}


def _mask(value: str) -> str:
    if not value:
        return ""
    if len(value) <= 8:
        return "********"
    return value[:4] + "********" + value[-4:]
