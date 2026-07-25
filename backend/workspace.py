import uuid
from datetime import datetime, timezone
from typing import Optional
from .database import get_db
from .models import Workspace, WorkspaceLog, VideoFile


async def create_workspace(
    name: str, mode: str, description: str, settings: str,
    video_style: str = "telop", bgm_mode: str = "none", tts_engine: str = "auto",
    sub_mode: str = "",
) -> Workspace:
    id = str(uuid.uuid4())
    now = datetime.now(timezone.utc).isoformat()
    conn = await get_db()
    await conn.execute(
        "INSERT INTO workspaces (id, name, mode, description, settings, video_style, bgm_mode, tts_engine, sub_mode, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (id, name, mode, description, settings, video_style, bgm_mode, tts_engine, sub_mode, now, now),
    )
    await conn.commit()
    await conn.close()
    return Workspace(
        id=id, name=name, mode=mode, description=description,
        settings=settings, video_style=video_style, bgm_mode=bgm_mode, tts_engine=tts_engine,
        created_at=now, updated_at=now,
    )


async def list_workspaces() -> list[Workspace]:
    conn = await get_db()
    cursor = await conn.execute(
        "SELECT id, name, mode, description, settings, video_style, bgm_mode, tts_engine, sub_mode, created_at, updated_at, thumbnail FROM workspaces ORDER BY updated_at DESC"
    )
    rows = await cursor.fetchall()
    await conn.close()
    return [_row_to_workspace(row) for row in rows]


async def get_workspace(workspace_id: str) -> Optional[Workspace]:
    conn = await get_db()
    cursor = await conn.execute(
        "SELECT id, name, mode, description, settings, video_style, bgm_mode, tts_engine, sub_mode, created_at, updated_at, thumbnail FROM workspaces WHERE id = ?",
        (workspace_id,),
    )
    row = await cursor.fetchone()
    await conn.close()
    if row is None:
        return None
    return _row_to_workspace(row)


async def delete_workspace(workspace_id: str):
    conn = await get_db()
    await conn.execute("DELETE FROM workspaces WHERE id = ?", (workspace_id,))
    await conn.commit()
    await conn.close()


async def update_workspace_settings(workspace_id: str, settings: str):
    now = datetime.now(timezone.utc).isoformat()
    conn = await get_db()
    await conn.execute(
        "UPDATE workspaces SET settings = ?, updated_at = ? WHERE id = ?",
        (settings, now, workspace_id),
    )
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
    return [
        WorkspaceLog(
            id=row["id"], workspace_id=row["workspace_id"],
            level=row["level"], agent=row["agent"],
            message=row["message"], created_at=row["created_at"],
        )
        for row in rows
    ]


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
    return [
        VideoFile(
            id=row["id"], workspace_id=row["workspace_id"],
            filename=row["filename"], path=row["path"],
            size_bytes=row["size_bytes"], created_at=row["created_at"],
        )
        for row in rows
    ]


def _row_to_workspace(row) -> Workspace:
    return Workspace(
        id=row["id"],
        name=row["name"],
        mode=row["mode"],
        description=row["description"] if "description" in row.keys() else "",
        settings=row["settings"] if "settings" in row.keys() else "",
        video_style=row["video_style"] if "video_style" in row.keys() else "telop",
        bgm_mode=row["bgm_mode"] if "bgm_mode" in row.keys() else "none",
        tts_engine=row["tts_engine"] if "tts_engine" in row.keys() else "auto",
        sub_mode=row["sub_mode"] if "sub_mode" in row.keys() else "",
        created_at=row["created_at"],
        updated_at=row["updated_at"],
        thumbnail=row["thumbnail"] if "thumbnail" in row.keys() else None,
    )
