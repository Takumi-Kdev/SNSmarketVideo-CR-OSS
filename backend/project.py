import json
import uuid
from pathlib import Path
from datetime import datetime, timezone, timedelta
from .config import load_config, save_config

PROJECTS_FILE = Path(__file__).parent.parent / "data" / "projects.json"


def get_project(workspace_id: str) -> dict:
    """Get full project data for a workspace."""
    data = _load()
    project = data.get(workspace_id, {})
    project.setdefault("id", workspace_id)
    project.setdefault("status", "active")
    project.setdefault("phase", "production")
    project.setdefault("created_at", datetime.now(timezone.utc).isoformat())
    project.setdefault("brand_kit", _default_brand_kit())
    project.setdefault("content_calendar", [])
    project.setdefault("asset_library", {"scripts": [], "hashtags": [], "videos": [], "bgm": []})
    project.setdefault("timeline", [])
    project.setdefault("milestones", [])
    project.setdefault("drafts", [])
    project.setdefault("stats", _default_stats())
    return project


def save_project(workspace_id: str, project: dict):
    data = _load()
    data[workspace_id] = project
    _save(data)


def init_project(workspace_id: str, name: str, mode: str) -> dict:
    now = datetime.now(timezone.utc).isoformat()
    project = {
        "id": workspace_id, "name": name, "mode": mode,
        "status": "active", "phase": "production",
        "created_at": now, "updated_at": now,
        "brand_kit": _default_brand_kit(),
        "content_calendar": [], "asset_library": _default_asset_library(),
        "timeline": [{"time": now, "event": "project_created", "detail": f"プロジェクト「{name}」を作成"}],
        "milestones": [], "drafts": [], "stats": _default_stats(),
    }
    data = _load()
    data[workspace_id] = project
    _save(data)
    return project


# ─── Brand Kit ───

def _default_brand_kit() -> dict:
    return {
        "colors": {"primary": "#6366f1", "secondary": "#818cf8", "accent": "#c084fc"},
        "fonts": {"title": "Meiryo", "body": "Meiryo", "telop": "Meiryo"},
        "logo_path": "",
        "approved_phrases": [],
        "tone_of_voice": "",
        "target_audience": "",
        "hashtag_rules": {"always_include": [], "never_include": []},
        "bgm_preferences": {"moods": [], "genres": []},
    }


def update_brand_kit(workspace_id: str, brand_kit: dict):
    project = get_project(workspace_id)
    project["brand_kit"].update(brand_kit)
    project["updated_at"] = datetime.now(timezone.utc).isoformat()
    _add_timeline(project, "brand_kit_updated", "ブランドキットを更新")
    save_project(workspace_id, project)
    return project["brand_kit"]


# ─── Content Calendar ───

def add_calendar_event(workspace_id: str, event: dict) -> dict:
    project = get_project(workspace_id)
    event["id"] = str(uuid.uuid4())[:8]
    event.setdefault("created_at", datetime.now(timezone.utc).isoformat())
    event.setdefault("status", "scheduled")
    project["content_calendar"].append(event)
    _add_timeline(project, "calendar_added", f"投稿予定を追加: {event.get('title', '')[:30]}")
    save_project(workspace_id, project)
    return event


def get_calendar(workspace_id: str, days: int = 30) -> list[dict]:
    project = get_project(workspace_id)
    now = datetime.now(timezone.utc)
    cutoff = now - timedelta(days=days // 2)
    events = project.get("content_calendar", [])
    filtered = []
    for e in events:
        try:
            et = datetime.fromisoformat(e.get("scheduled_at", e.get("created_at", "")))
            if et >= cutoff:
                filtered.append(e)
        except Exception:
            filtered.append(e)
    return sorted(filtered, key=lambda e: e.get("scheduled_at", ""), reverse=True)


def mark_calendar_done(workspace_id: str, event_id: str):
    project = get_project(workspace_id)
    for e in project.get("content_calendar", []):
        if e.get("id") == event_id:
            e["status"] = "completed"
            e["completed_at"] = datetime.now(timezone.utc).isoformat()
            _add_timeline(project, "calendar_done", f"投稿完了: {e.get('title', '')[:30]}")
            project["stats"]["total_posts"] = project["stats"].get("total_posts", 0) + 1
    save_project(workspace_id, project)


# ─── Asset Library ───

def _default_asset_library() -> dict:
    return {"scripts": [], "hashtags": [], "videos": [], "bgm": []}


def add_asset(workspace_id: str, asset_type: str, asset_data: dict):
    project = get_project(workspace_id)
    asset_data["id"] = str(uuid.uuid4())[:8]
    asset_data["created_at"] = datetime.now(timezone.utc).isoformat()
    asset_data["usage_count"] = 0
    lib = project.get("asset_library", _default_asset_library())
    lib.setdefault(asset_type, []).append(asset_data)
    project["asset_library"] = lib
    _add_timeline(project, "asset_added", f"アセット追加: {asset_type} {asset_data.get('title','')[:20]}")
    save_project(workspace_id, project)


def get_assets(workspace_id: str, asset_type: str = "") -> list[dict]:
    project = get_project(workspace_id)
    lib = project.get("asset_library", {})
    if asset_type:
        return lib.get(asset_type, [])
    return lib


def reuse_asset(workspace_id: str, asset_id: str):
    project = get_project(workspace_id)
    for atype in project.get("asset_library", {}):
        for asset in project["asset_library"][atype]:
            if asset.get("id") == asset_id:
                asset["usage_count"] = asset.get("usage_count", 0) + 1
                asset["last_used"] = datetime.now(timezone.utc).isoformat()
    save_project(workspace_id, project)


# ─── Timeline & Milestones ───

def _add_timeline(project: dict, event_type: str, detail: str):
    project.setdefault("timeline", []).append({
        "time": datetime.now(timezone.utc).isoformat(),
        "event": event_type,
        "detail": detail,
    })
    if len(project["timeline"]) > 200:
        project["timeline"] = project["timeline"][-200:]


def add_milestone(workspace_id: str, title: str, target_date: str = ""):
    project = get_project(workspace_id)
    milestone = {
        "id": str(uuid.uuid4())[:8],
        "title": title,
        "target_date": target_date or datetime.now(timezone.utc).isoformat(),
        "completed": False,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    project["milestones"].append(milestone)
    save_project(workspace_id, project)
    return milestone


def get_timeline(workspace_id: str, limit: int = 50) -> list[dict]:
    project = get_project(workspace_id)
    return project.get("timeline", [])[-limit:]


# ─── Drafts ───

def save_draft(workspace_id: str, draft: dict) -> dict:
    project = get_project(workspace_id)
    draft["id"] = str(uuid.uuid4())[:8]
    draft["created_at"] = datetime.now(timezone.utc).isoformat()
    draft["status"] = "draft"
    project.setdefault("drafts", []).append(draft)
    save_project(workspace_id, project)
    return draft


def get_drafts(workspace_id: str) -> list[dict]:
    project = get_project(workspace_id)
    return project.get("drafts", [])


def publish_draft(workspace_id: str, draft_id: str):
    project = get_project(workspace_id)
    for d in project.get("drafts", []):
        if d.get("id") == draft_id:
            d["status"] = "published"
            d["published_at"] = datetime.now(timezone.utc).isoformat()
    save_project(workspace_id, project)


# ─── Project Stats ───

def _default_stats() -> dict:
    return {"total_posts": 0, "total_views": 0, "total_likes": 0, "streak_days": 0, "best_performing": {}}


def get_project_stats(workspace_id: str) -> dict:
    project = get_project(workspace_id)
    return project.get("stats", _default_stats())


def update_project_phase(workspace_id: str, phase: str):
    valid = ["planning", "production", "review", "optimization", "archived"]
    if phase not in valid:
        return {"error": f"Invalid phase. Valid: {valid}"}
    project = get_project(workspace_id)
    project["phase"] = phase
    project["updated_at"] = datetime.now(timezone.utc).isoformat()
    _add_timeline(project, "phase_changed", f"フェーズ変更: {phase}")
    save_project(workspace_id, project)
    return {"status": "ok", "phase": phase}


def _load() -> dict:
    if PROJECTS_FILE.exists():
        try:
            with open(PROJECTS_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {}


def _save(data: dict):
    PROJECTS_FILE.parent.mkdir(parents=True, exist_ok=True)
    with open(PROJECTS_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
