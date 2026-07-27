import uuid
from datetime import datetime, timezone
from typing import Optional
from .database import get_db
from .models import Workspace, WorkspaceLog, VideoFile

WS_COLS = "id, name, mode, description, settings, video_style, bgm_mode, tts_engine, sub_mode, output_dir, created_at, updated_at, thumbnail"


async def create_workspace(
    name: str, mode: str, description: str, settings: str,
    video_style: str = "telop", bgm_mode: str = "none", tts_engine: str = "auto",
    sub_mode: str = "", output_dir: str = "",
) -> Workspace:
    id = str(uuid.uuid4())
    now = datetime.now(timezone.utc).isoformat()
    conn = await get_db()
    await conn.execute(
        "INSERT INTO workspaces (id, name, mode, description, settings, video_style, bgm_mode, tts_engine, sub_mode, output_dir, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (id, name, mode, description, settings, video_style, bgm_mode, tts_engine, sub_mode, output_dir, now, now),
    )
    await conn.commit()
    await conn.close()
    return Workspace(
        id=id, name=name, mode=mode, description=description,
        settings=settings, video_style=video_style, bgm_mode=bgm_mode, tts_engine=tts_engine,
        sub_mode=sub_mode, output_dir=output_dir, created_at=now, updated_at=now,
    )


async def list_workspaces() -> list[Workspace]:
    conn = await get_db()
    cursor = await conn.execute(f"SELECT {WS_COLS} FROM workspaces ORDER BY updated_at DESC")
    rows = await cursor.fetchall()
    await conn.close()
    return [_row_to_ws(row) for row in rows]


async def get_workspace(workspace_id: str) -> Optional[Workspace]:
    conn = await get_db()
    cursor = await conn.execute(f"SELECT {WS_COLS} FROM workspaces WHERE id = ?", (workspace_id,))
    row = await cursor.fetchone()
    await conn.close()
    if row is None:
        return None
    return _row_to_ws(row)


async def delete_workspace(workspace_id: str):
    conn = await get_db()
    await conn.execute("DELETE FROM workspaces WHERE id = ?", (workspace_id,))
    await conn.commit()
    await conn.close()


async def update_workspace_settings(workspace_id: str, settings: str):
    now = datetime.now(timezone.utc).isoformat()
    conn = await get_db()
    await conn.execute("UPDATE workspaces SET settings = ?, updated_at = ? WHERE id = ?", (settings, now, workspace_id))
    await conn.commit()
    await conn.close()


async def update_workspace_config(
    workspace_id: str, settings: str = "",
    video_style: str = "telop", bgm_mode: str = "none", tts_engine: str = "auto",
):
    now = datetime.now(timezone.utc).isoformat()
    conn = await get_db()
    await conn.execute(
        "UPDATE workspaces SET settings = ?, video_style = ?, bgm_mode = ?, tts_engine = ?, updated_at = ? WHERE id = ?",
        (settings, video_style, bgm_mode, tts_engine, now, workspace_id),
    )
    await conn.commit()
    await conn.close()


async def update_output_dir(workspace_id: str, output_dir: str):
    now = datetime.now(timezone.utc).isoformat()
    conn = await get_db()
    await conn.execute("UPDATE workspaces SET output_dir = ?, updated_at = ? WHERE id = ?", (output_dir, now, workspace_id))
    await conn.commit()
    await conn.close()


async def add_log(workspace_id: str, level: str, agent: str, message: str) -> WorkspaceLog:
    now = datetime.now(timezone.utc).isoformat()
    conn = await get_db()
    cursor = await conn.execute(
        "INSERT INTO workspace_logs (workspace_id, level, agent, message, created_at) VALUES (?, ?, ?, ?, ?)",
        (workspace_id, level, agent, message, now),
    )
    log_id = cursor.lastrowid
    await conn.commit()
    await conn.close()
    return WorkspaceLog(id=log_id, workspace_id=workspace_id, level=level, agent=agent, message=message, created_at=now)


async def list_logs(workspace_id: str) -> list[WorkspaceLog]:
    conn = await get_db()
    cursor = await conn.execute(
        "SELECT id, workspace_id, level, agent, message, created_at FROM workspace_logs WHERE workspace_id = ? ORDER BY id DESC LIMIT 200",
        (workspace_id,),
    )
    rows = await cursor.fetchall()
    await conn.close()
    return [WorkspaceLog(id=r["id"], workspace_id=r["workspace_id"], level=r["level"], agent=r["agent"], message=r["message"], created_at=r["created_at"]) for r in rows]


async def add_video_file(workspace_id: str, filename: str, path_str: str, size_bytes: int) -> VideoFile:
    now = datetime.now(timezone.utc).isoformat()
    conn = await get_db()
    cursor = await conn.execute(
        "INSERT INTO video_files (workspace_id, filename, path, size_bytes, created_at) VALUES (?, ?, ?, ?, ?)",
        (workspace_id, filename, path_str, size_bytes, now),
    )
    vid_id = cursor.lastrowid
    await conn.commit()
    await conn.close()
    return VideoFile(id=vid_id, workspace_id=workspace_id, filename=filename, path=path_str, size_bytes=size_bytes, created_at=now)


async def list_video_files(workspace_id: str) -> list[VideoFile]:
    conn = await get_db()
    cursor = await conn.execute(
        "SELECT id, workspace_id, filename, path, size_bytes, created_at FROM video_files WHERE workspace_id = ? ORDER BY id DESC",
        (workspace_id,),
    )
    rows = await cursor.fetchall()
    await conn.close()
    return [VideoFile(id=r["id"], workspace_id=r["workspace_id"], filename=r["filename"], path=r["path"], size_bytes=r["size_bytes"], created_at=r["created_at"]) for r in rows]


def _row_to_ws(row) -> Workspace:
    def g(key, default=""):
        return row[key] if key in row.keys() else default
    return Workspace(
        id=g("id"), name=g("name"), mode=g("mode"), description=g("description", ""),
        settings=g("settings", ""), video_style=g("video_style", "telop"),
        bgm_mode=g("bgm_mode", "none"), tts_engine=g("tts_engine", "auto"),
        sub_mode=g("sub_mode", ""), output_dir=g("output_dir", ""),
        created_at=g("created_at"), updated_at=g("updated_at"), thumbnail=g("thumbnail"),
    )
