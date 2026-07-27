import asyncio
import os
import sys
import json
import psutil
from pathlib import Path
from contextlib import asynccontextmanager

from fastapi import FastAPI, WebSocket, WebSocketDisconnect, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, JSONResponse

from .database import ensure_db
from .models import (
    CreateWorkspaceRequest, SendCommandRequest, UpdateWorkspaceConfig,
    ResourceStatus, Workspace, WorkspaceLog, VideoFile,
)
from .workspace import (
    create_workspace, list_workspaces, get_workspace, delete_workspace,
    update_workspace_settings, update_workspace_config, update_output_dir,
    add_log, list_logs, add_video_file, list_video_files,
)
from .websocket import manager as ws_manager
from .tools import (
    check_all_tools, download_ffmpeg, get_download_progress,
    download_piper, get_piper_progress, get_blender_path, validate_blender_path,
    download_noto_font, get_font_path,
)
from .installer import install_musicgen_async, get_install_progress
from .config import save_config, load_config, get_deepseek_api_key
from .llm.deepseek import analyze_command
from .task_queue import get_task_queue
from .scheduler import start_scheduler, get_cached_trends, collect_trends
from .video import generate_simple_video
from .engines.tts import get_tts_engine
from .engines.animation import BlenderEngine
from .engines.music import MusicGenEngine
from .engines.cropper import VideoCropper
from .engines.encoder import check_amf_support, get_best_encoder
from .performance import get_detailed_resources, measure_operation
from .engines.templates import list_templates
from .engines.rigify import RigifyEngine
from .batch import get_batch_manager
from .trends.brave import collect_trends_brave
from .sns.youtube import get_auth_url, upload_video, save_youtube_token
from .llm.scriptwriter import generate_script
from .engines.whisper import WhisperEngine
from .analytics.collector import get_dashboard_summary, get_youtube_stats, save_analytics
from .sns.publisher import publish_to_platforms, generate_multiplatform_metadata
from .engines.multiformat import MultiFormatExporter
from .sns.tiktok_manual import get_tiktok_upload_info, mark_tiktok_posted, get_tiktok_post_status
from .sns.rumble import post_to_rumble, save_rumble_credentials
from .sns.facebook import post_to_facebook, get_facebook_auth_url, exchange_facebook_token
from .sns.twitter import post_to_twitter, get_twitter_auth_url
from .diagnostics import (
    run_full_diagnosis, collect_error_log, export_error_logs,
    validate_api_key, DIAGNOSIS_FILE,
)
from .tailscale import get_tailscale_status, get_tailscale_url, check_tailscale_installed
from .engines.memory import get_memory, record_video, analyze_and_learn, get_horizontal_count
from .engines.compiler import VideoCompiler, check_horizontal_threshold
from .engines.mailer import send_daily_report, send_error_alert, send_horizontal_alert, send_email
from .llm.cost_optimizer import get_cost_summary, estimate_tokens
from .storage import get_storage_status, compress_videos, archive_old_videos, cleanup_empty_dirs
from .project import (
    get_project, init_project, save_project,
    update_brand_kit, add_calendar_event, get_calendar, mark_calendar_done,
    add_asset, get_assets, reuse_asset,
    add_milestone, get_timeline,
    save_draft, get_drafts, publish_draft,
    get_project_stats, update_project_phase,
)
from .resource_guard import check_resources, broadcast_resource_warning, get_gpu_semaphore, select_encoder
from .monitor import anomaly_monitor, get_task_stats, get_uptime_str, record_task
from .command_runner import get_runner
from .posts_api import get_posts_history, get_scheduled_posts, get_posts_stats, record_post_event
from .settings_api import (
    get_all_settings, update_settings, get_cleanup_candidates,
    execute_cleanup, backup_settings, restore_settings, copy_workspace_settings,
)
from .tool_manager import get_all_tools_status, install_tool, get_progress, download_font
from .engines.smart_cropper import SmartCropper
from .moderation import moderate_text, moderate_script, moderate_video_content
from .engines.enhancer import VideoEnhancer

BASE_DIR = Path(__file__).parent.parent
DATA_DIR = BASE_DIR / "data"
OUTPUT_DIR = BASE_DIR / "output"
DIST_DIR = BASE_DIR / "dist"

os.environ["APP_DATA_DIR"] = str(DATA_DIR)
DATA_DIR.mkdir(parents=True, exist_ok=True)
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


async def _resolve_output_dir(workspace_id: str) -> str:
    """Get the output directory for a workspace. Creates it if needed."""
    ws = await get_workspace(workspace_id)
    if ws and ws.output_dir:
        path = ws.output_dir
    else:
        path = str(OUTPUT_DIR / workspace_id)
    os.makedirs(path, exist_ok=True)
    return path


async def log_broadcast(workspace_id: str, level: str, agent: str, message: str) -> WorkspaceLog:
    log = await add_log(workspace_id, level, agent, message)
    payload = {
        "type": "log",
        "workspace_id": workspace_id,
        "log": log.model_dump(),
    }
    await ws_manager.broadcast(payload)
    if level == "error":
        # Determine which tool is mentioned for help link
        tool_hint = None
        for tool_key in ["ffmpeg", "blender", "piper", "musicgen"]:
            if tool_key in message.lower():
                tool_hint = tool_key
                break
        await ws_manager.broadcast({
            "type": "error",
            "workspace_id": workspace_id,
            "message": f"[{agent}] {message}",
            "tool_hint": tool_hint,
        })
    return log


@asynccontextmanager
async def lifespan(app: FastAPI):
    await ensure_db()
    # Start trend collection scheduler
    asyncio.create_task(start_scheduler(
        broadcast_func=lambda msg: ws_manager.broadcast(msg)
    ))
    # Start anomaly monitor
    asyncio.create_task(anomaly_monitor(broadcast=True))
    yield
    # Cleanup on shutdown
    get_runner().cleanup_all()


app = FastAPI(title="Short Video Maker", version="0.1.1", lifespan=lifespan)


@app.get("/api/health")
async def health():
    return {"status": "ok"}


# ─── Workspace CRUD ───

@app.get("/api/workspaces", response_model=list[Workspace])
async def api_list_workspaces():
    return await list_workspaces()


@app.post("/api/workspaces", response_model=Workspace)
async def api_create_workspace(req: CreateWorkspaceRequest):
    ws = await create_workspace(
        req.name, req.mode, req.description, req.settings,
        req.video_style, req.bgm_mode, req.tts_engine,
        req.sub_mode if hasattr(req, "sub_mode") else "",
        req.output_dir if hasattr(req, "output_dir") else "",
    )
    # Initialize project
    init_project(ws.id, ws.name, ws.mode)
    await log_broadcast(ws.id, "info", "システム", f"ワークスペース「{ws.name}」が作成されました")
    await ws_manager.broadcast({"type": "workspace_created", "workspace": ws.model_dump()})
    return ws


@app.get("/api/workspaces/{workspace_id}")
async def api_get_workspace(workspace_id: str):
    ws = await get_workspace(workspace_id)
    if ws is None:
        raise HTTPException(status_code=404, detail="not found")
    return ws


@app.delete("/api/workspaces/{workspace_id}")
async def api_delete_workspace(workspace_id: str):
    await delete_workspace(workspace_id)
    await ws_manager.broadcast({"type": "workspace_deleted", "workspace_id": workspace_id})
    return {"status": "deleted"}


@app.put("/api/workspaces/{workspace_id}/settings")
async def api_update_settings(workspace_id: str, settings: dict):
    await update_workspace_settings(workspace_id, settings.get("settings", ""))
    return {"status": "updated"}


@app.put("/api/workspaces/{workspace_id}/output_dir")
async def api_update_output_dir(workspace_id: str, req: dict):
    path = req.get("output_dir", "")
    await update_output_dir(workspace_id, path)
    return {"status": "updated", "output_dir": path}


@app.put("/api/workspaces/{workspace_id}/config")
async def api_update_config(workspace_id: str, req: UpdateWorkspaceConfig):
    await update_workspace_config(
        workspace_id, req.settings, req.video_style, req.bgm_mode, req.tts_engine,
    )
    return {"status": "updated"} 


# ─── Logs ───

@app.get("/api/workspaces/{workspace_id}/logs", response_model=list[WorkspaceLog])
async def api_list_logs(workspace_id: str):
    return await list_logs(workspace_id)


# ─── Video Files ───

@app.get("/api/workspaces/{workspace_id}/videos", response_model=list[VideoFile])
async def api_list_videos(workspace_id: str):
    return await list_video_files(workspace_id)


# ─── Video Preview ───

@app.get("/api/video/{workspace_id}/{filename}")
async def serve_video(workspace_id: str, filename: str):
    filepath = OUTPUT_DIR / workspace_id / filename
    if not filepath.exists():
        raise HTTPException(status_code=404, detail="Video not found")
    return FileResponse(str(filepath), media_type="video/mp4")


# ─── Resource Status ───

@app.get("/api/resources", response_model=ResourceStatus)
async def api_resources():
    cpu = psutil.cpu_percent(interval=0.5)
    mem = psutil.virtual_memory()
    mem_percent = mem.percent
    mem_used = round(mem.used / (1024**3), 1)
    mem_total = round(mem.total / (1024**3), 1)
    estimated_watts = 150.0 + (cpu * 2.0) + (mem_percent * 0.5)
    cost_yen = round(estimated_watts / 1000.0 * 27.0, 1)
    return ResourceStatus(
        cpu_percent=cpu,
        gpu_percent=0.0,
        memory_percent=mem_percent,
        memory_used_gb=mem_used,
        memory_total_gb=mem_total,
        electricity_cost_yen=cost_yen,
    )


@app.get("/api/resources/detailed")
async def api_detailed_resources():
    return get_detailed_resources()


@app.get("/api/performance")
async def api_performance():
    from .performance import get_metrics
    return get_metrics()


# ─── Error resolution helper ───

TOOL_HELP = {
    "ffmpeg": {
        "name": "FFmpeg",
        "download_url": "https://www.gyan.dev/ffmpeg/builds/ffmpeg-release-essentials.zip",
        "install_guide": "セットアップ画面の「自動DL」ボタンを押すか、上記URLからZIPをダウンロードして展開してください。",
    },
    "blender": {
        "name": "Blender",
        "download_url": "https://www.blender.org/download/",
        "install_guide": "公式サイトからインストーラーをダウンロードし、セットアップ画面でblender.exeのパスを設定してください。",
    },
    "piper": {
        "name": "Piper TTS",
        "download_url": "https://github.com/rhasspy/piper/releases",
        "install_guide": "セットアップ画面の「ダウンロード」ボタンで自動インストールできます。手動の場合はpiper.exeをtools/piper/に配置してください。",
    },
    "musicgen": {
        "name": "MusicGen",
        "command": "pip install audiocraft",
        "install_guide": "コマンドプロンプトで pip install audiocraft を実行するか、セットアップ画面のインストールボタンを使用してください。\nVisual Studio Build Toolsが必要な場合: https://visualstudio.microsoft.com/downloads/#build-tools-for-visual-studio-2022",
    },
}


@app.get("/api/help/{tool_name}")
async def api_tool_help(tool_name: str):
    return TOOL_HELP.get(tool_name, {"message": "ヘルプ情報がありません"})


# ─── Video Cropper (Horizontal → Short) ───

@app.post("/api/cropper/analyze")
async def api_analyze_video(req: dict):
    path = req.get("path", "")
    if not path or not os.path.exists(path):
        raise HTTPException(status_code=400, detail="File not found")
    info = await VideoCropper.analyze_video(path)
    roi = await VideoCropper.detect_roi(path, info["width"], info["height"], info["duration"])
    return {"info": info, "roi": roi}


@app.post("/api/cropper/convert")
async def api_convert_video(req: dict):
    input_path = req.get("path", "")
    workspace_id = req.get("workspace_id", "default")
    roi = req.get("roi")
    add_text = req.get("text")
    bgm_mode = req.get("bgm_mode")

    if not input_path or not os.path.exists(input_path):
        raise HTTPException(status_code=400, detail="Input file not found")

    output_dir = str(OUTPUT_DIR / workspace_id)

    # Generate BGM if requested
    bgm_path = None
    if bgm_mode == "musicgen":
        bgm_engine = MusicGenEngine()
        if bgm_engine.is_available():
            bgm_path = os.path.join(output_dir, "bgm_convert.wav")
            bgm_result = await bgm_engine.generate(getattr(req, "bgm_mood", "calm"), 10, bgm_path)
            if not bgm_result.success:
                bgm_path = None

    result = await VideoCropper.convert(input_path, output_dir, roi, add_text, bgm_path)
    return {"success": result.success, "output_path": result.output_path, "error": result.error, "metadata": result.metadata}


# ─── AMF / GPU Encoder Status ───

@app.get("/api/encoder/status")
async def api_encoder_status():
    return {
        "amf_supported": check_amf_support(),
        "best_encoder": get_best_encoder(),
        "gpu": get_detailed_resources().get("gpu", {}),
    }


# ─── GPU Warning ───

@app.get("/api/gpu/status")
async def api_gpu_status():
    res = get_detailed_resources()
    gpu = res.get("gpu", {})
    mem_total = gpu.get("memory_total_mb", 0)
    warning = mem_total > 0 and mem_total > 14000
    return {
        "gpu": gpu,
        "warning": warning,
        "message": "GPUメモリが上限に近づいています。画質を下げることを推奨します。" if warning else "",
    }


# ─── Templates ───

@app.get("/api/templates")
async def api_list_templates():
    return list_templates()


# ─── Batch Generation ───

@app.post("/api/batch/submit")
async def api_batch_submit(req: dict):
    workspace_id = req.get("workspace_id", "")
    commands = req.get("commands", [])
    priority = req.get("priority", 2)
    if not commands:
        raise HTTPException(status_code=400, detail="No commands provided")
    bm = get_batch_manager()
    tasks = await bm.submit_batch(workspace_id, commands, priority)
    return {"accepted": len(tasks), "tasks": [t.to_dict() for t in tasks]}


@app.post("/api/batch/submit_single")
async def api_batch_submit_single(req: dict):
    workspace_id = req.get("workspace_id", "")
    command = req.get("command", "")
    priority = req.get("priority", 2)
    if not command:
        raise HTTPException(status_code=400, detail="No command provided")
    bm = get_batch_manager()
    task = await bm.submit(workspace_id, command, priority)
    return {"accepted": True, "task": task.to_dict()}


@app.get("/api/batch/status")
async def api_batch_status():
    return get_batch_manager().get_status()


# ─── OpenCV Install ───

@app.post("/api/tools/opencv/install")
async def api_install_opencv():
    try:
        import cv2
        return {"status": "ok", "installed": True}
    except ImportError:
        import subprocess, sys
        try:
            subprocess.run([sys.executable, "-m", "pip", "install", "opencv-python"], capture_output=True, timeout=120)
            import cv2
            return {"status": "ok", "installed": True}
        except Exception as e:
            return {"status": "error", "message": f"pip install opencv-python を手動で実行してください: {str(e)}"}


# ─── pytrends Install ───

@app.post("/api/tools/pytrends/install")
async def api_install_pytrends():
    try:
        from pytrends.request import TrendReq
        return {"status": "ok", "installed": True}
    except ImportError:
        import subprocess, sys
        try:
            subprocess.run([sys.executable, "-m", "pip", "install", "pytrends"], capture_output=True, timeout=120)
            from pytrends.request import TrendReq
            return {"status": "ok", "installed": True}
        except Exception as e:
            return {"status": "error", "message": f"pip install pytrends を手動で実行してください: {str(e)}"}


# ─── Brave Search Trends ───

@app.post("/api/trends/refresh_brave")
async def api_refresh_trends_brave():
    trends = await collect_trends_brave()
    return {"count": len(trends), "source": "brave" if any(t["source"] == "brave_search" for t in trends) else "fallback"}


# ─── Rigify ───

@app.get("/api/rigify/options")
async def api_rigify_options():
    return {
        "characters": RigifyEngine.CHARACTERS,
        "motions": RigifyEngine.MOTIONS,
    }


@app.post("/api/rigify/generate")
async def api_rigify_generate(req: dict):
    engine = RigifyEngine()
    if not engine.is_available():
        raise HTTPException(status_code=400, detail="Blender not available")

    ws_id = req.get("workspace_id", "default")
    output_dir = str(OUTPUT_DIR / ws_id)
    result = await engine.generate(
        req.get("character", "human"),
        req.get("motion", "walk"),
        output_dir,
        template_id=req.get("template_id", "studio"),
    )
    return {"success": result.success, "output_path": result.output_path, "metadata": result.metadata, "error": result.error}


# ─── YouTube SNS ───

@app.get("/api/sns/youtube/auth_url")
async def api_youtube_auth_url():
    return {"url": get_auth_url()}


@app.get("/api/sns/youtube/callback")
async def api_youtube_callback(code: str = ""):
    if not code:
        return {"success": False, "error": "No code provided"}
    return save_youtube_token(code)


@app.post("/api/sns/youtube/upload")
async def api_youtube_upload(req: dict):
    return await upload_video(
        req.get("video_path", ""),
        req.get("title", "Short Video Maker Output"),
        req.get("description", ""),
        req.get("tags"),
        req.get("privacy", "private"),
    )


# ─── AI Narration ───

@app.post("/api/llm/script")
async def api_generate_script(req: dict):
    theme = req.get("theme", "")
    tone = req.get("tone", "bright")
    if not theme:
        raise HTTPException(status_code=400, detail="Theme required")
    return await generate_script(theme, tone)


# ─── Whisper Subtitles ───

@app.post("/api/whisper/transcribe")
async def api_whisper_transcribe(req: dict):
    ws_id = req.get("workspace_id", "default")
    video_path = req.get("video_path", "")
    if not video_path or not os.path.exists(video_path):
        raise HTTPException(status_code=400, detail="Video file required")

    engine = WhisperEngine()
    if not engine.is_available():
        return {"success": False, "error": "Whisper not installed. Run: pip install openai-whisper"}

    output_dir = str(OUTPUT_DIR / ws_id)
    result = await engine.transcribe(video_path, output_dir)
    return {"success": result.success, "output_path": result.output_path, "metadata": result.metadata, "error": result.error}


@app.post("/api/whisper/burn")
async def api_whisper_burn(req: dict):
    video_path = req.get("video_path", "")
    srt_path = req.get("srt_path", "")
    ws_id = req.get("workspace_id", "default")

    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_path = os.path.join(str(OUTPUT_DIR / ws_id), f"subtitled_{ts}.mp4")

    engine = WhisperEngine()
    result = await engine.burn_subtitles(video_path, srt_path, output_path)
    return {"success": result.success, "output_path": result.output_path, "error": result.error}


# ─── Analytics ───

@app.get("/api/analytics/dashboard")
async def api_analytics_dashboard():
    return await get_dashboard_summary()


@app.get("/api/analytics/youtube/{video_id}")
async def api_youtube_analytics(video_id: str):
    stats = await get_youtube_stats(video_id)
    if "error" not in stats:
        await save_analytics("youtube", video_id, stats.get("title", ""),
                             stats.get("views", 0), stats.get("likes", 0),
                             stats.get("comments", 0), stats.get("published_at", ""),
                             stats.get("thumbnail", ""))
    return stats


# ─── Multi-Publish ───

@app.post("/api/publish/multi")
async def api_multi_publish(req: dict):
    return await publish_to_platforms(
        req.get("video_path", ""),
        req.get("platforms", ["youtube"]),
        req.get("workspace_id", "default"),
    )


@app.post("/api/publish/metadata")
async def api_generate_metadata(req: dict):
    return await generate_multiplatform_metadata(req.get("theme", ""))


# ─── Multi-Format Export ───

@app.get("/api/export/formats")
async def api_export_formats():
    return MultiFormatExporter.FORMATS


@app.post("/api/export/multi")
async def api_export_multi_format(req: dict):
    exporter = MultiFormatExporter()
    ws_id = req.get("workspace_id", "default")
    results = await exporter.export_all(
        req.get("video_path", ""),
        str(OUTPUT_DIR / ws_id),
        req.get("formats"),
        req.get("text"),
    )
    return {k: {"success": v.success, "output_path": v.output_path, "error": v.error}
            for k, v in results.items()}


# ─── TikTok Manual ───

@app.post("/api/sns/tiktok/info")
async def api_tiktok_upload_info(req: dict):
    return await get_tiktok_upload_info(req.get("video_path", ""), req.get("workspace_id", "default"))


@app.post("/api/sns/tiktok/mark-posted")
async def api_tiktok_mark_posted(req: dict):
    return mark_tiktok_posted(req.get("workspace_id", "default"), req.get("video_path", ""))


@app.get("/api/sns/tiktok/status")
async def api_tiktok_status(video_path: str = ""):
    return get_tiktok_post_status(video_path)


# ─── Rumble ───

@app.post("/api/sns/rumble/credentials")
async def api_rumble_save_credentials(req: dict):
    return save_rumble_credentials(req.get("email", ""), req.get("password", ""))


@app.post("/api/sns/rumble/post")
async def api_rumble_post(req: dict):
    return await post_to_rumble(
        req.get("video_path", ""),
        req.get("title", ""),
        req.get("description", ""),
        req.get("tags", []),
        req.get("privacy", "public"),
        req.get("headless", True),
    )


# ─── Facebook ───

@app.get("/api/sns/facebook/auth_url")
async def api_facebook_auth_url():
    return {"url": get_facebook_auth_url()}


@app.get("/api/sns/facebook/callback")
async def api_facebook_callback(code: str = ""):
    if not code:
        return {"success": False, "error": "No code"}
    return exchange_facebook_token(code)


@app.post("/api/sns/facebook/post")
async def api_facebook_post(req: dict):
    return await post_to_facebook(
        req.get("video_path", ""),
        req.get("title", ""),
        req.get("description", ""),
    )


# ─── X (Twitter) ───

@app.get("/api/sns/twitter/auth_url")
async def api_twitter_auth_url():
    return {"url": get_twitter_auth_url()}


@app.post("/api/sns/twitter/post")
async def api_twitter_post(req: dict):
    return await post_to_twitter(
        req.get("video_path", ""),
        req.get("text", ""),
    )


# ─── SNS Platform Status ───

@app.get("/api/sns/status")
async def api_sns_status():
    config = load_config()
    return {
        "youtube": {"available": bool(config.get("youtube_refresh_token")), "type": "oauth"},
        "tiktok": {"available": True, "type": "manual"},
        "instagram": {"available": bool(config.get("facebook_access_token")), "type": "oauth"},
        "facebook": {"available": bool(config.get("facebook_access_token")), "type": "oauth"},
        "x": {"available": bool(config.get("twitter_access_token", "")), "type": "oauth"},
        "rumble": {"available": bool(config.get("rumble_email")), "type": "playwright"},
    }


# ─── System Diagnosis ───

@app.get("/api/system/diagnose")
async def api_system_diagnose():
    return await run_full_diagnosis()


@app.get("/api/system/diagnose/status")
async def api_diagnose_status():
    if DIAGNOSIS_FILE.exists():
        try:
            with open(DIAGNOSIS_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {"overall_status": "unknown", "checks": []}


# ─── API Key Validation ───

@app.post("/api/system/validate-key")
async def api_validate_key(req: dict):
    return validate_api_key(req.get("type", ""), req.get("key", ""))


# ─── Error Logs ───

@app.post("/api/system/error-log")
async def api_collect_error(req: dict):
    path = collect_error_log(
        req.get("type", "unknown"),
        req.get("module", "unknown"),
        req.get("message", ""),
        req.get("trace", ""),
    )
    return {"path": path}


@app.post("/api/system/export-logs")
async def api_export_logs():
    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    zip_path = str(Path(__file__).parent.parent / "data" / f"error_logs_{ts}.zip")
    result = export_error_logs(zip_path)
    if result and os.path.exists(result):
        return FileResponse(result, filename=f"error_logs_{ts}.zip")
    return {"error": "No logs to export"}


@app.get("/api/tools/status")
async def api_tools_status():
    return get_all_tools_status()


# ─── Setup Wizard Config ───

@app.get("/api/setup/status")
async def api_setup_status():
    config = load_config()
    has_essential = bool(config.get("deepseek_api_key") or os.environ.get("DEEPSEEK_API_KEY"))
    return {
        "setup_complete": config.get("_setup_complete", False),
        "has_essential_api": has_essential,
    }


@app.post("/api/setup/complete")
async def api_setup_complete():
    save_config({"_setup_complete": True})
    return {"status": "ok"}


# ─── Workspace Memory ───

@app.get("/api/workspaces/{workspace_id}/memory")
async def api_workspace_memory(workspace_id: str):
    return get_memory(workspace_id)


@app.post("/api/workspaces/{workspace_id}/memory/learn")
async def api_memory_learn(workspace_id: str):
    return analyze_and_learn(workspace_id)


# ─── Video Compilation ───

@app.get("/api/compiler/check/{workspace_id}")
async def api_check_compilation(workspace_id: str):
    threshold = load_config().get("horizontal_threshold", 5)
    return await check_horizontal_threshold(workspace_id, threshold)


@app.post("/api/compiler/compile")
async def api_compile_videos(req: dict):
    ws_id = req.get("workspace_id", "default")
    paths = req.get("video_paths", [])
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_path = str(OUTPUT_DIR / ws_id / f"compilation_{ts}.mp4")
    compiler = VideoCompiler()
    result = await compiler.compile(paths, output_path)
    return {"success": result.success, "output_path": result.output_path, "error": result.error, "metadata": result.metadata}


# ─── DeepSeek Cost ───

@app.get("/api/llm/cost")
async def api_cost_summary_endpoint():
    return get_cost_summary()


# ─── Auto-Generation Schedule ───

@app.put("/api/workspaces/{workspace_id}/schedule")
async def api_update_schedule(workspace_id: str, req: dict):
    try:
        config = load_config()
        schedules = config.get("auto_schedules", {})
        schedules[workspace_id] = {
            "mode": req.get("mode", "manual"),
            "daily_count": req.get("daily_count", 0),
            "time_range_start": req.get("time_range_start", 9),
            "time_range_end": req.get("time_range_end", 18),
            "enabled": req.get("enabled", False),
            "updated_at": datetime.now(timezone.utc).isoformat(),
        }
        save_config({"auto_schedules": schedules})
        return {"status": "ok"}
    except Exception as e:
        return {"status": "error", "message": str(e)}


@app.get("/api/workspaces/{workspace_id}/schedule")
async def api_get_schedule(workspace_id: str):
    config = load_config()
    return config.get("auto_schedules", {}).get(workspace_id, {"mode": "manual", "daily_count": 0, "enabled": False})


# ─── Email ───

@app.post("/api/email/send")
async def api_send_email(req: dict):
    return await send_email(
        req.get("to", ""), req.get("subject", ""),
        req.get("body_text", ""), req.get("body_html", ""),
    )


@app.post("/api/email/daily-report")
async def api_send_daily_report(req: dict):
    return await send_daily_report(req.get("to", load_config().get("notification_email", "")))


@app.post("/api/email/error-alert")
async def api_send_error_alert(req: dict):
    return await send_error_alert(
        load_config().get("notification_email", ""),
        req.get("error_type", "unknown"),
        req.get("message", ""),
    )


@app.post("/api/email/horizontal-alert")
async def api_send_horizontal_alert(req: dict):
    return await send_horizontal_alert(
        load_config().get("notification_email", ""),
        req.get("workspace_id", ""),
        req.get("count", 0),
    )


# ─── Storage Management ───

@app.get("/api/storage/status")
async def api_storage_status():
    return get_storage_status()


@app.post("/api/storage/compress")
async def api_storage_compress(req: dict | None = None):
    max_size = (req or {}).get("max_size_mb", 100)
    return await compress_videos(max_size)


@app.post("/api/storage/archive")
async def api_storage_archive(req: dict | None = None):
    retention = (req or {}).get("retention_days", 30)
    return await archive_old_videos(retention)


@app.post("/api/storage/cleanup")
async def api_storage_cleanup():
    removed = cleanup_empty_dirs()
    return {"removed_dirs": removed}


# ─── Monitoring ───

@app.get("/api/monitor/stats")
async def api_monitor_stats():
    return get_task_stats()


@app.get("/api/monitor/uptime")
async def api_monitor_uptime():
    return {"uptime": get_uptime_str(), "uptime_seconds": get_uptime_seconds()}


@app.get("/api/monitor/resources")
async def api_monitor_resources():
    return check_resources(output_dir=str(OUTPUT_DIR))


@app.get("/api/monitor/health")
async def api_monitor_full_health():
    import time, psutil
    start = time.perf_counter()
    try:
        import urllib.request
        urllib.request.urlopen("http://127.0.0.1:8899/api/health", timeout=2)
        api_ok = True
    except Exception:
        api_ok = False
    rt = time.perf_counter() - start

    mem = psutil.virtual_memory()
    from .task_queue import get_task_queue
    tq = get_task_queue()
    queued = sum(q.qsize() for q in tq.queues.values())

    return {
        "api_ok": api_ok,
        "response_time_s": round(rt, 3),
        "memory_percent": mem.percent,
        "memory_available_gb": round(mem.available / (1024**3), 1),
        "queue_depth": queued,
        "uptime": get_uptime_str(),
    }


# ─── Posts Dashboard ───

@app.get("/api/posts/history")
async def api_posts_history(
    workspace_id: str = "", platform: str = "", status: str = "",
    from_date: str = "", to_date: str = "", limit: int = 50,
):
    return await get_posts_history(workspace_id, platform, status, from_date, to_date, limit)


@app.get("/api/posts/scheduled")
async def api_posts_scheduled():
    return await get_scheduled_posts()


@app.get("/api/posts/stats")
async def api_posts_stats(workspace_id: str = "", platform: str = ""):
    return await get_posts_stats(workspace_id, platform)


# ═══════════════════════════════════════
#  SETTINGS & LONG-TERM MANAGEMENT
# ═══════════════════════════════════════

@app.get("/api/settings/all")
async def api_settings_all():
    return await get_all_settings()


@app.put("/api/settings/update")
async def api_settings_update(req: dict):
    return update_settings(req.get("category", ""), req.get("data", {}))


@app.get("/api/workspace/cleanup/candidates")
async def api_cleanup_candidates():
    return await get_cleanup_candidates()


@app.post("/api/workspace/cleanup/execute")
async def api_cleanup_execute(req: dict):
    return execute_cleanup(req.get("ids", []))


@app.post("/api/settings/backup")
async def api_settings_backup():
    path = backup_settings()
    return FileResponse(path, filename=os.path.basename(path))


@app.post("/api/settings/restore")
async def api_settings_restore(req: dict):
    return restore_settings(req.get("zip_path", ""))


@app.post("/api/workspace/copy_settings")
async def api_copy_settings(req: dict):
    return copy_workspace_settings(req.get("from_id", ""), req.get("to_id", ""))


# ─── Unified Tool Manager ───

@app.get("/api/tools/progress")
async def api_tools_progress(tool_id: str = ""):
    return get_progress(tool_id)


@app.post("/api/tools/fonts/download")
async def api_download_font():
    return download_font()


@app.post("/api/tools/blender/path")
async def api_set_blender_path(req: dict):
    path = req.get("path", "")
    if path and os.path.exists(path):
        from .config import save_config
        save_config({"blender_path": path})
        return {"status": "ok"}
    return {"status": "error", "message": "Invalid path"}


# ─── Smart Cropper (Content-Aware H→S) ───

@app.post("/api/cropper/smart/analyze")
async def api_smart_analyze(req: dict):
    input_path = req.get("path", "")
    if not input_path or not os.path.exists(input_path):
        raise HTTPException(status_code=400, detail="File not found")
    return await SmartCropper.analyze(input_path)


@app.post("/api/cropper/smart/convert")
async def api_smart_convert(req: dict):
    input_path = req.get("path", "")
    workspace_id = req.get("workspace_id", "default")
    clips = req.get("clips", [])
    add_text = req.get("text", "")

    if not clips:
        # Auto-select top 3 highlights
        analysis = await SmartCropper.analyze(input_path)
        clips = analysis.get("recommended_clips", [])[:3]

    output_dir = str(OUTPUT_DIR / workspace_id)
    return await SmartCropper.convert_to_shorts(input_path, output_dir, clips, add_text)


# ═══════════════════════════════════════
#  PROJECT MANAGEMENT (Long-term)
# ═══════════════════════════════════════

@app.get("/api/workspaces/{workspace_id}/project")
async def api_get_project(workspace_id: str):
    return get_project(workspace_id)


@app.put("/api/workspaces/{workspace_id}/project/phase")
async def api_project_phase(workspace_id: str, req: dict):
    return update_project_phase(workspace_id, req.get("phase", "production"))


@app.get("/api/workspaces/{workspace_id}/project/stats")
async def api_project_stats(workspace_id: str):
    return get_project_stats(workspace_id)


# Brand Kit
@app.get("/api/workspaces/{workspace_id}/brandkit")
async def api_get_brandkit(workspace_id: str):
    return get_project(workspace_id).get("brand_kit", {})


@app.put("/api/workspaces/{workspace_id}/brandkit")
async def api_update_brandkit(workspace_id: str, req: dict):
    return update_brand_kit(workspace_id, req)


# Content Calendar
@app.get("/api/workspaces/{workspace_id}/calendar")
async def api_get_calendar(workspace_id: str, days: int = 30):
    return get_calendar(workspace_id, days)


@app.post("/api/workspaces/{workspace_id}/calendar")
async def api_add_calendar(workspace_id: str, req: dict):
    return add_calendar_event(workspace_id, req)


@app.post("/api/workspaces/{workspace_id}/calendar/{event_id}/done")
async def api_calendar_done(workspace_id: str, event_id: str):
    mark_calendar_done(workspace_id, event_id)
    return {"status": "ok"}


# Asset Library
@app.get("/api/workspaces/{workspace_id}/assets")
async def api_get_assets(workspace_id: str, type: str = ""):
    return get_assets(workspace_id, type)


@app.post("/api/workspaces/{workspace_id}/assets")
async def api_add_asset(workspace_id: str, req: dict):
    add_asset(workspace_id, req.get("type", "other"), req.get("data", {}))
    return {"status": "ok"}


@app.post("/api/workspaces/{workspace_id}/assets/{asset_id}/reuse")
async def api_reuse_asset(workspace_id: str, asset_id: str):
    reuse_asset(workspace_id, asset_id)
    return {"status": "ok"}


# Timeline & Milestones
@app.get("/api/workspaces/{workspace_id}/timeline")
async def api_get_timeline(workspace_id: str, limit: int = 50):
    return get_timeline(workspace_id, limit)


@app.post("/api/workspaces/{workspace_id}/milestones")
async def api_add_milestone(workspace_id: str, req: dict):
    return add_milestone(workspace_id, req.get("title", ""), req.get("target_date", ""))


# Drafts
@app.get("/api/workspaces/{workspace_id}/drafts")
async def api_get_drafts(workspace_id: str):
    return get_drafts(workspace_id)


@app.post("/api/workspaces/{workspace_id}/drafts")
async def api_save_draft(workspace_id: str, req: dict):
    return save_draft(workspace_id, req)


@app.post("/api/workspaces/{workspace_id}/drafts/{draft_id}/publish")
async def api_publish_draft(workspace_id: str, draft_id: str):
    publish_draft(workspace_id, draft_id)
    return {"status": "ok"}


# ─── Tailscale ───

@app.get("/api/tailscale/status")
async def api_tailscale_status():
    return get_tailscale_status()


@app.get("/api/tailscale/url")
async def api_tailscale_url():
    url = get_tailscale_url()
    qr_data = ""
    if url:
        # Generate QR code as SVG data URL
        qr_data = _generate_qr_svg(url)
    return {"url": url, "qr_svg": qr_data, "installed": check_tailscale_installed()}


def _generate_qr_svg(data: str) -> str:
    """Generate a simple QR code-like SVG (basic matrix representation)."""
    # Simple hash-based visual indicator for the URL
    import hashlib
    h = hashlib.md5(data.encode()).hexdigest()
    cells = []
    for i in range(25):
        for j in range(25):
            idx = (i * 25 + j) % len(h)
            if int(h[idx], 16) > 7:
                cells.append(f'<rect x="{j*10}" y="{i*10}" width="10" height="10" fill="#6366f1"/>')
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 250 250" width="250" height="250"><rect width="250" height="250" fill="white"/>{"".join(cells)}</svg>'


# ─── Updates (incremental refresh) ───

@app.get("/api/updates")
async def api_updates(since: str = ""):
    now_dt = datetime.now(timezone.utc)
    workspaces = await list_workspaces()
    resources = await api_resources()
    ts_status = get_tailscale_status()
    data = {
        "timestamp": now_dt.isoformat(),
        "workspaces": [w.model_dump() for w in workspaces] if workspaces else [],
        "resources": resources,
        "tailscale": ts_status,
    }
    return data


# ─── PWA Manifest & Service Worker ───

@app.get("/manifest.json")
async def serve_manifest():
    manifest_path = BASE_DIR / "public" / "manifest.json"
    if manifest_path.exists():
        return FileResponse(str(manifest_path), media_type="application/manifest+json")
    return {}


@app.get("/sw.js")
async def serve_sw():
    sw_path = BASE_DIR / "public" / "sw.js"
    if sw_path.exists():
        return FileResponse(str(sw_path), media_type="application/javascript")
    return ""


@app.get("/icons/{filename}")
async def serve_icon(filename: str):
    icon_path = BASE_DIR / "public" / "icons" / filename
    if icon_path.exists():
        return FileResponse(str(icon_path))
    # Serve a simple SVG placeholder
    from fastapi.responses import Response
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" width="512" height="512" viewBox="0 0 512 512"><rect width="512" height="512" fill="#6366f1"/><text x="256" y="280" text-anchor="middle" fill="white" font-size="120" font-family="sans-serif">SM</text></svg>'
    return Response(content=svg, media_type="image/svg+xml")


# ─── Tool Detection ───

@app.get("/api/tools")
async def api_check_tools():
    return check_all_tools()


# ─── FFmpeg Auto-Setup ───

@app.post("/api/tools/ffmpeg/download")
async def api_download_ffmpeg(req: dict | None = None):
    manual_path = req.get("path") if req else None
    try:
        download_ffmpeg(manual_path=manual_path)
        return {"status": "started"}
    except Exception as e:
        return JSONResponse(status_code=500, content={"error": str(e)})


@app.get("/api/tools/ffmpeg/progress")
async def api_ffmpeg_progress():
    return get_download_progress()


# ─── Piper TTS ───

@app.post("/api/tools/piper/download")
async def api_download_piper():
    download_piper()
    return {"status": "started"}


@app.get("/api/tools/piper/progress")
async def api_piper_progress():
    return get_piper_progress()


# ─── MusicGen Install ───

@app.post("/api/tools/musicgen/install")
async def api_install_musicgen():
    install_musicgen_async()
    return {"status": "started"}


@app.get("/api/tools/musicgen/progress")
async def api_musicgen_progress():
    p = get_install_progress()
    if p.get("tool") == "musicgen":
        return p
    return {"tool": "musicgen", "status": "idle", "percent": 0, "message": ""}


@app.post("/api/tools/musicgen/manual-done")
async def api_musicgen_manual_done():
    """User manually installed audiocraft - re-check availability."""
    try:
        import importlib
        importlib.import_module("audiocraft")
        return {"status": "ok", "installed": True}
    except ImportError:
        return {"status": "ok", "installed": False}


# ─── Blender Validation ───

@app.post("/api/tools/blender/validate")
async def api_validate_blender(req: dict):
    path = req.get("path", "")
    if not path:
        return {"valid": False, "error": "パスが指定されていません"}
    result = validate_blender_path(path)
    if result["valid"]:
        save_config({"blender_path": path})
    return result


# ─── Blender Path Config ───

@app.post("/api/tools/blender/path")
async def api_set_blender_path(req: dict):
    path = req.get("path", "")
    if path and os.path.exists(path):
        os.environ["BLENDER_PATH"] = path
    return {"status": "ok", "path": get_blender_path()}


# ─── Config ───

@app.get("/api/config")
async def api_get_config():
    return load_config()


@app.post("/api/config")
async def api_save_config(req: dict):
    save_config(req)
    return {"status": "ok"}


# ─── DeepSeek LLM ───

@app.post("/api/llm/analyze")
async def api_llm_analyze(req: dict):
    command = req.get("command", "")
    settings = req.get("settings", "")
    result = await analyze_command(command, settings)
    return result


# ─── Trends ───

@app.get("/api/trends")
async def api_get_trends():
    return get_cached_trends()


@app.post("/api/trends/refresh")
async def api_refresh_trends():
    trends = await collect_trends()
    return {"count": len(trends)}


# ─── Font Download ───

@app.post("/api/tools/fonts/download")
async def api_download_font():
    download_noto_font()
    font = get_font_path()
    return {"status": "ok", "font_path": font if font else None}


# ─── Send Command ───

@app.post("/api/workspaces/{workspace_id}/command")
async def api_send_command(workspace_id: str, req: SendCommandRequest):
    # Content safety check
    mod = moderate_text(req.command)
    if not mod["safe"]:
        await log_broadcast(workspace_id, "error", "安全審査", f"違反検出: {', '.join(mod.get('flags', ['不適切な内容']))}")
        await ws_manager.broadcast({"type": "error", "workspace_id": workspace_id, "message": mod['recommendation']})
        return {"status": "blocked", "moderation": mod}

    await log_broadcast(workspace_id, "info", "オーケストレーター", f"指示を受け付けました: {req.command}")

    ws = await get_workspace(workspace_id)
    settings = ws.settings if ws else ""
    script_data = await analyze_command(req.command, settings)

    await log_broadcast(workspace_id, "info", "オーケストレーター",
                        f"解析結果: subject={script_data.get('subject')}, action={script_data.get('action')}, "
                        f"style={script_data.get('style')}, bgm={script_data.get('bgm_mood')}")

    tq = get_task_queue()
    await tq.submit(
        workspace_id=workspace_id,
        command=req.command,
        script_data=script_data,
        on_complete_async=lambda ctx: _run_video_generation_from_analysis(workspace_id, ctx),
    )

    return {"status": "accepted", "analysis": script_data}


async def _run_video_generation_from_analysis(workspace_id: str, ctx: dict):
    """Public async entry point called from task queue."""
    await _run_video_generation_from_analysis_sync(workspace_id, ctx.get("command", ""))


async def _run_video_generation_from_analysis_sync(workspace_id: str, command: str):
    """Synchronous video generation from command (used by batch manager)."""
    # Get workspace and analyze command
    ws = await get_workspace(workspace_id)
    settings = ws.settings if ws else ""
    from .llm.deepseek import analyze_command
    ctx = await analyze_command(command, settings)
    return await _do_video_generation(workspace_id, ctx)


async def _do_video_generation(workspace_id: str, ctx: dict):
    try:
        ws = await get_workspace(workspace_id)
        if ws is None:
            return

        output_dir = await _resolve_output_dir(workspace_id)
        style = ctx.get("style", ws.video_style)
        # Only use 3d if workspace setting matches and Blender is available
        if style == "3d" and ws.video_style in ("3d", "3d"):
            pass  # allow 3d
        else:
            style = ws.video_style  # fall back to workspace setting

        if style == "3d":
            if not BlenderEngine().is_available():
                await log_broadcast(workspace_id, "warn", "システム", "Blenderが見つからないため、テロップ解説モードに切り替えます")
                style = "telop"

        if style == "3d":
            await _run_blender_generation(workspace_id, ctx.get("command", ""), ws, output_dir, ctx)
        else:
            texts = [ctx.get("narration", ctx.get("command", ""))]
            await generate_simple_video(workspace_id, texts, output_dir, add_log_func=log_broadcast, tts_prefer=ws.tts_engine)

        await _collect_and_register_videos(workspace_id, output_dir)

        # Generate BGM if configured
        if ws.bgm_mode == "musicgen":
            await _generate_bgm(workspace_id, ctx, output_dir)

    except Exception as e:
        await log_broadcast(workspace_id, "error", "システム", f"動画生成エラー: {str(e)}")
        await ws_manager.broadcast({
            "type": "error",
            "workspace_id": workspace_id,
            "message": f"動画生成に失敗しました: {str(e)}",
        })


async def _generate_bgm(workspace_id: str, ctx: dict, output_dir: str):
    engine = MusicGenEngine()
    if not engine.is_available():
        await log_broadcast(workspace_id, "warn", "BGM生成", "MusicGenが利用できません")
        return

    mood = ctx.get("bgm_mood", "calm")
    dur = ctx.get("duration_seconds", 10)
    bgm_path = os.path.join(output_dir, "bgm.wav")

    await log_broadcast(workspace_id, "info", "BGM生成", f"BGM生成中... mood={mood}, duration={dur}s")
    result = await engine.generate(mood, dur, bgm_path)
    if result.success:
        await log_broadcast(workspace_id, "info", "BGM生成", f"BGM生成完了: {result.output_path}")
    else:
        await log_broadcast(workspace_id, "warn", "BGM生成", f"BGM生成失敗: {result.error}")


async def _run_blender_generation(workspace_id: str, command: str, ws: Workspace, output_dir: str, ctx: dict | None = None, template_id: str = "default"):
    engine = BlenderEngine()
    if not engine.is_available():
        await log_broadcast(workspace_id, "error", "システム", "Blenderが見つかりません。セットアップ画面でパスを設定してください。")
        return

    await log_broadcast(workspace_id, "info", "Blender制御", "Blenderアニメーション生成を開始します...")

    action = ctx.get("action", "idle") if ctx else "idle"
    subject = ctx.get("subject", "character") if ctx else "character"

    script_data = {
        "subject": subject,
        "action": action,
        "style": "3d",
        "duration_seconds": ctx.get("duration_seconds", 5) if ctx else 5,
        "duration_frames": (ctx.get("duration_seconds", 5) if ctx else 5) * 30,
    }

    await log_broadcast(workspace_id, "info", "Blender制御", f"シーン設定: subject={subject}, action={action}")
    result = await engine.generate(script_data, output_dir, template_id=template_id)

    if not result.success:
        await log_broadcast(workspace_id, "error", "Blender制御", f"レンダリング失敗: {result.error}")
        return

    frame_count = (result.metadata or {}).get("frame_count", 0)
    await log_broadcast(workspace_id, "info", "Blender制御", f"レンダリング完了: {frame_count}フレーム")

    tts = get_tts_engine(ws.tts_engine)
    audio_path = os.path.join(output_dir, "narration.wav")
    tts_text = ctx.get("narration", command[:200]) if ctx else command[:200]
    tts_result = await tts.generate(tts_text, audio_path)

    if not tts_result.success:
        await log_broadcast(workspace_id, "warn", "音声生成", f"TTS失敗、無音で続行: {tts_result.error}")

    await log_broadcast(workspace_id, "info", "編集者", "FFmpegで動画を合成中...")
    await _compose_blender_video(workspace_id, output_dir, result.output_path, audio_path)


async def _compose_blender_video(workspace_id: str, output_dir: str, frames_dir: str, audio_path: str):
    import subprocess as _sp
    from .tools import get_ffmpeg_path
    ffmpeg = get_ffmpeg_path()
    if not ffmpeg:
        return

    ts = __import__("datetime").datetime.now().strftime("%Y%m%d_%H%M%S")
    output_video = os.path.join(output_dir, f"blender_output_{ts}.mp4")

    cmd = [
        ffmpeg,
        "-r", "30",
        "-i", os.path.join(frames_dir, "frame_%04d.png"),
        "-c:v", "libx264",
        "-preset", "ultrafast",
        "-crf", "23",
        "-pix_fmt", "yuv420p",
        "-movflags", "+faststart",
        "-y",
        output_video,
    ]

    if os.path.exists(audio_path):
        cmd = [
            ffmpeg,
            "-r", "30",
            "-i", os.path.join(frames_dir, "frame_%04d.png"),
            "-i", audio_path,
            "-c:v", "libx264",
            "-preset", "ultrafast",
            "-crf", "23",
            "-pix_fmt", "yuv420p",
            "-c:a", "aac",
            "-b:a", "128k",
            "-shortest",
            "-movflags", "+faststart",
            "-y",
            output_video,
        ]

    _sp.run(cmd, capture_output=True, timeout=120)


async def _collect_and_register_videos(workspace_id: str, output_dir: str):
    import glob as _glob
    found_any = False
    for entry in sorted(_glob.glob(os.path.join(output_dir, "*.mp4")), key=lambda p: os.path.getmtime(p), reverse=True):
        if os.path.getsize(entry) > 0:
            fname = os.path.basename(entry)
            size = os.path.getsize(entry)
            await add_video_file(workspace_id, fname, entry, size)
            await log_broadcast(workspace_id, "info", "システム", f"動画ファイルを保存しました: {fname}")
            found_any = True

    await ws_manager.broadcast({
        "type": "generation_complete" if found_any else "generation_failed",
        "workspace_id": workspace_id,
    }    )


# ─── WebSocket ───

@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await ws_manager.connect(websocket)
    try:
        while True:
            data = await websocket.receive_text()
            try:
                msg = json.loads(data)
                if msg.get("type") == "ping":
                    await ws_manager.send_to(websocket, {"type": "pong"})
            except json.JSONDecodeError:
                pass
    except WebSocketDisconnect:
        ws_manager.disconnect(websocket)
    except Exception:
        ws_manager.disconnect(websocket)


# ─── Content Moderation ───

@app.post("/api/moderation/check")
async def api_moderation_check(req: dict):
    return moderate_text(req.get("text", ""))


# ─── Video Enhancer ───

@app.post("/api/enhancer/thumbnail")
async def api_enhancer_thumbnail(req: dict):
    ws_id = req.get("workspace_id", "default")
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    output = str(OUTPUT_DIR / ws_id / f"thumb_{ts}.png")
    return await VideoEnhancer.generate_thumbnail(
        req.get("video_path", ""), output, req.get("time_offset", 0.5),
    )


# ─── Open Output Folder ───

@app.post("/api/open-folder")
async def api_open_folder(path_req: dict):
    path = path_req.get("path", str(OUTPUT_DIR))
    try:
        os.startfile(path)
    except Exception:
        pass
    return {"status": "ok"}


# ─── Mobile Page ───

MOBILE_HTML = r"""<!DOCTYPE html>
<html lang="ja">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0, user-scalable=no">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-status-bar-style" content="black-translucent">
<meta name="theme-color" content="#6366f1">
<link rel="manifest" href="/manifest.json">
<title>Short Video Maker</title>
<style>
*{margin:0;padding:0;box-sizing:border-box}
body{font-family:'Segoe UI',system-ui,sans-serif;background:#0f172a;color:#e2e8f0;min-height:100vh}
.container{max-width:600px;margin:0 auto;padding:16px}
h1{font-size:1.2rem;color:white;margin-bottom:16px;text-align:center;padding:12px;background:#1e293b;border-radius:12px}
.card{background:#1e293b;border-radius:12px;padding:16px;margin-bottom:12px;cursor:pointer}
.card h2{font-size:1rem;color:white;margin-bottom:8px}
.card p{font-size:0.85rem;color:#94a3b8}
.btn{display:block;width:100%;padding:12px;background:#6366f1;color:white;border:none;border-radius:8px;font-size:0.9rem;margin-top:8px;cursor:pointer}
.btn:disabled{background:#334155;color:#64748b}
.input{width:100%;padding:12px;background:#0f172a;border:1px solid #334155;border-radius:8px;color:white;font-size:0.9rem;margin-top:8px}
select.input{appearance:auto}
.log{font-size:0.75rem;color:#94a3b8;padding:4px 0;border-bottom:1px solid #334155}
.log.error{color:#f87171;font-weight:bold}
.error-banner{background:#7f1d1d;border:1px solid #ef4444;border-radius:8px;padding:10px 12px;margin-bottom:12px;font-size:0.8rem;display:none}
.error-banner.show{display:block}
.error-banner a{color:#60a5fa}
.status{display:flex;gap:8px;margin-bottom:16px}
.stat{flex:1;background:#1e293b;border-radius:8px;padding:10px;text-align:center}
.stat .value{font-size:1.2rem;font-weight:bold;color:white}
.stat .label{font-size:0.7rem;color:#94a3b8;margin-top:2px}
.tabs{display:flex;gap:4px;margin-bottom:12px}
.tab{flex:1;padding:8px;text-align:center;background:#1e293b;border-radius:8px;color:#94a3b8;font-size:0.8rem;cursor:pointer}
.tab.active{background:#6366f1;color:white}
.hidden{display:none}
video{width:100%;border-radius:8px;margin-top:8px;background:#000}
.toast{position:fixed;top:16px;left:16px;right:16px;background:#ef4444;color:white;padding:12px 16px;border-radius:8px;font-size:0.85rem;z-index:999;display:none;animation:slideIn .3s}
.toast.show{display:block}
@keyframes slideIn{from{transform:translateY(-100%);opacity:0}to{transform:translateY(0);opacity:1}}
</style>
</head>
<body>
<div class="container">
<h1>Short Video Maker</h1>
<div class="toast" id="toast"></div>
<div class="error-banner" id="errorBanner"></div>
<div id="installBanner" class="card" style="display:none;background:#6366f1;color:white;text-align:center">
  <p style="font-size:0.9rem;margin-bottom:8px">アプリとしてインストール</p>
  <button class="btn" style="background:white;color:#6366f1" onclick="installPWA()">ホーム画面に追加</button>
  <button style="background:none;border:none;color:white;font-size:0.7rem;margin-top:4px" onclick="document.getElementById('installBanner').style.display='none'">閉じる</button>
</div>
<div id="tailscaleStatus" class="card" style="display:flex;align-items:center;gap:8px;padding:8px 12px">
  <span id="tsIndicator" style="width:10px;height:10px;border-radius:50%;background:#ef4444;display:inline-block"></span>
  <span id="tsText" style="font-size:0.75rem;color:#94a3b8">Tailscale: 確認中...</span>
  <span id="tsIp" style="font-size:0.7rem;color:#6366f1;margin-left:auto"></span>
</div>
<button id="refreshBtn" onclick="refreshAll()" style="width:100%;padding:8px;background:#1e293b;border:1px solid #334155;border-radius:8px;color:#94a3b8;font-size:0.8rem;margin-bottom:8px;cursor:pointer">🔄 更新</button>
<div class="status" id="resourceStatus">
<div class="stat"><div class="value" id="cpuVal">--</div><div class="label">CPU</div></div>
<div class="stat"><div class="value" id="memVal">--</div><div class="label">Memory</div></div>
<div class="stat"><div class="value" id="costVal">--</div><div class="label">Cost/h</div></div>
</div>
<div class="tabs">
<div class="tab active" onclick="switchTab('workspaces')">Workspaces</div>
<div class="tab" onclick="switchTab('command')">Send</div>
</div>
<div id="tabWorkspaces"></div>
<div id="tabCommand" class="hidden">
<select class="input" id="wsSelect"><option>Loading...</option></select>
<input class="input" id="cmdInput" placeholder="e.g. Create 3 Shorts about trending topics">
<button class="btn" onclick="sendCommand()">Send</button>
</div>
<div id="logs" style="margin-top:16px;max-height:300px;overflow-y:auto"></div>
<div id="preview" class="hidden" style="margin-top:12px"></div>
</div>
<script>
const HOST=window.location.origin;
let ws,activeTab='workspaces',currentWsId=null;
function toast(msg){const t=document.getElementById('toast');t.textContent=msg;t.classList.add('show');setTimeout(()=>t.classList.remove('show'),4000)}
function switchTab(t){activeTab=t;document.querySelectorAll('.tab').forEach((e,i)=>e.classList.toggle('active',(i===0&&t==='workspaces')||(i===1&&t==='command')));document.getElementById('tabWorkspaces').classList.toggle('hidden',t!=='workspaces');document.getElementById('tabCommand').classList.toggle('hidden',t!=='command')}
async function loadData(){try{const[wsR,resR]=await Promise.all([fetch(HOST+'/api/workspaces'),fetch(HOST+'/api/resources')]);const wsData=await wsR.json();const resData=await resR.json();renderWorkspaces(wsData);renderResources(resData);updateWsSelect(wsData)}catch(e){}}
function renderWorkspaces(list){const el=document.getElementById('tabWorkspaces');if(!list.length){el.innerHTML='<div class="card"><p>No workspaces yet. Create one from the desktop app.</p></div>';return}el.innerHTML=list.map(w=>`<div class="card" onclick="showDetail('${w.id}')"><h2>${w.name}</h2><p>Mode: ${w.mode} | Updated: ${new Date(w.updated_at).toLocaleString()}</p>${w.has_running_task?'<span style="color:#4ade80">Running...</span>':''}</div>`).join('')}
function renderResources(r){document.getElementById('cpuVal').textContent=r.cpu_percent+'%';document.getElementById('memVal').textContent=r.memory_used_gb+'/'+r.memory_total_gb+'GB';document.getElementById('costVal').textContent='Y'+r.electricity_cost_yen}
function updateWsSelect(list){const sel=document.getElementById('wsSelect');sel.innerHTML=list.map(w=>`<option value="${w.id}">${w.name}</option>`).join('')||'<option>None</option>'}
async function showDetail(wsId){currentWsId=wsId;switchTab('workspaces');await loadLogs();await loadVideos()}
async function loadLogs(){if(!currentWsId)return;const el=document.getElementById('logs');try{const r=await fetch(HOST+'/api/workspaces/'+currentWsId+'/logs');const logs=await r.json();el.innerHTML=logs.map(l=>`<div class="log${l.level==='error'?' error':''}"><span style="color:#6366f1">[${l.agent}]</span> ${l.message}<span style="float:right;color:#475569">${new Date(l.created_at).toLocaleTimeString()}</span></div>`).join('')||'<p style="color:#94a3b8;padding:8px">No logs yet</p>'}catch(e){el.innerHTML='<p style="color:red;padding:8px">Failed to load logs</p>'}}
async function loadVideos(){if(!currentWsId)return;const el=document.getElementById('preview');try{const r=await fetch(HOST+'/api/workspaces/'+currentWsId+'/videos');const vids=await r.json();if(!vids.length){el.classList.add('hidden');return}el.classList.remove('hidden');el.innerHTML='<h3 style="font-size:0.9rem;color:white;margin-bottom:8px">Videos</h3>'+vids.map(v=>`<div class="card" style="padding:8px"><p style="font-size:0.8rem;color:white;margin-bottom:6px">${v.filename} (${(v.size_bytes/1024/1024).toFixed(1)}MB)</p><video controls src="${HOST}/api/video/${currentWsId}/${v.filename}" style="width:100%;border-radius:8px"></video></div>`).join('')}catch(e){}}
async function sendCommand(){const wsId=document.getElementById('wsSelect').value;const cmd=document.getElementById('cmdInput').value;if(!wsId||!cmd)return;try{const r=await fetch(HOST+'/api/workspaces/'+wsId+'/command',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({command:cmd})});document.getElementById('cmdInput').value='';currentWsId=wsId;switchTab('workspaces');loadLogs()}catch(e){toast('Failed to send command')}}
function connectWs(){const p=location.protocol==='https:'?'wss:':'ws:';ws=new WebSocket(p+'//'+location.host+'/ws');ws.onmessage=e=>{try{const m=JSON.parse(e.data);if(m.type==='error'){toast(m.message);if(m.tool_hint){fetch(HOST+'/api/help/'+m.tool_hint).then(r=>r.json()).then(h=>{const eb=document.getElementById('errorBanner');eb.innerHTML='<strong>'+h.name+':</strong> '+m.message+'<br><small>'+h.install_guide+' <a href=\"'+h.download_url+'\" target=\"_blank\">Download</a></small>';eb.classList.add('show')})}}if(m.type==='generation_complete'){if(currentWsId===m.workspace_id){loadVideos();loadLogs()}}if(m.type==='log'){if(currentWsId===m.workspace_id){loadLogs()}}loadData()}catch(ex){}};ws.onclose=()=>setTimeout(connectWs,3000)}
loadData();connectWs();setInterval(loadData,10000);setInterval(()=>{if(currentWsId)loadLogs()},3000);setInterval(()=>{if(currentWsId)loadVideos()},5000);setInterval(loadTailscale,30000);loadTailscale();

// PWA install
let deferredPrompt;
window.addEventListener('beforeinstallprompt',(e)=>{e.preventDefault();deferredPrompt=e;document.getElementById('installBanner').style.display='block'});
function installPWA(){if(deferredPrompt){deferredPrompt.prompt();deferredPrompt.userChoice.then(()=>{document.getElementById('installBanner').style.display='none';deferredPrompt=null})}}
if('serviceWorker' in navigator){navigator.serviceWorker.register('/sw.js').catch(()=>{})}

// Tailscale status
async function loadTailscale(){try{const r=await fetch(HOST+'/api/tailscale/status');const s=await r.json();const ind=document.getElementById('tsIndicator');const txt=document.getElementById('tsText');const ip=document.getElementById('tsIp');if(s.connected){ind.style.background='#4ade80';txt.textContent='Tailscale: online';ip.textContent=s.ip||''}else if(s.installed){ind.style.background='#facc15';txt.textContent='Tailscale: connecting'}else{ind.style.background='#ef4444';txt.textContent='Tailscale: not installed'}}catch(e){}}

// Pull to refresh
let touchStartY=0,touchMoved=false;
document.addEventListener('touchstart',(e)=>{touchStartY=e.touches[0].clientY;touchMoved=false},{passive:true});
document.addEventListener('touchmove',(e)=>{if(e.touches[0].clientY-touchStartY>80&&window.scrollY===0&&!touchMoved){touchMoved=true}},{passive:true});
document.addEventListener('touchend',async()=>{if(touchMoved&&window.scrollY===0){document.getElementById('refreshBtn').textContent='更新中...';await loadData();document.getElementById('refreshBtn').textContent='完了';setTimeout(()=>document.getElementById('refreshBtn').textContent='更新',1000);touchMoved=false}});

// Refresh all
async function refreshAll(){document.getElementById('refreshBtn').textContent='更新中...';await loadData();if(currentWsId){await loadLogs();await loadVideos()}await loadTailscale();document.getElementById('refreshBtn').textContent='完了';setTimeout(()=>document.getElementById('refreshBtn').textContent='更新',1000)}
</script>
</body>
</html>"""


@app.get("/mobile")
async def mobile_page():
    from fastapi.responses import HTMLResponse
    return HTMLResponse(content=MOBILE_HTML)


# ─── Static Files ───

if DIST_DIR.exists():
    app.mount("/", StaticFiles(directory=str(DIST_DIR), html=True), name="static")
else:
    @app.get("/")
    async def root():
        from fastapi.responses import HTMLResponse
        return HTMLResponse(content="<html><body style='background:#0f172a;color:white;font-family:sans-serif;padding:40px;text-align:center'><h1>Short Video Maker v0.1.1</h1><p>Backend running. Run <code>npm run build</code> for desktop UI.</p><p><a href='/mobile' style='color:#6366f1'>Mobile Page</a></p></body></html>")


def run_server(host: str = "0.0.0.0", port: int = 8899):
    import uvicorn
    uvicorn.run("backend.main:app", host=host, port=port, reload=False, log_level="info")
