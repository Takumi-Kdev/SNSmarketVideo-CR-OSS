import json
from pathlib import Path
from datetime import datetime, timezone, timedelta
from .database import get_db


async def get_posts_history(
    workspace_id: str = "",
    platform: str = "",
    status: str = "",
    from_date: str = "",
    to_date: str = "",
    limit: int = 50,
) -> list[dict]:
    conn = await get_db()
    conditions = ["1=1"]
    params = []

    if workspace_id:
        conditions.append("workspace_id = ?")
        params.append(workspace_id)
    if platform:
        conditions.append("platform = ?")
        params.append(platform)
    if status and status != "all":
        conditions.append("post_status = ?")
        params.append(status)
    if from_date:
        conditions.append("collected_at >= ?")
        params.append(from_date)
    if to_date:
        conditions.append("collected_at <= ?")
        params.append(to_date)

    where = " AND ".join(conditions)

    # Try query with new fields; fall back gracefully
    try:
        cursor = await conn.execute(
            f"SELECT platform, video_id, title, views, likes, comments, published_at, thumbnail, collected_at, post_status, scheduled_at, platform_post_url, error_message FROM analytics WHERE {where} ORDER BY collected_at DESC LIMIT ?",
            params + [limit],
        )
    except Exception:
        # Fallback: query without new columns
        cursor = await conn.execute(
            f"SELECT platform, video_id, title, views, likes, comments, published_at, thumbnail, collected_at FROM analytics WHERE {where} ORDER BY collected_at DESC LIMIT ?",
            params + [limit],
        )

    rows = await cursor.fetchall()
    await conn.close()

    posts = []
    for row in rows:
        posts.append({
            "platform": row["platform"],
            "video_id": row["video_id"],
            "title": row["title"],
            "views": row["views"],
            "likes": row["likes"],
            "comments": row["comments"],
            "published_at": row["published_at"],
            "thumbnail": row["thumbnail"],
            "collected_at": row["collected_at"],
            "post_status": row["post_status"] if "post_status" in row.keys() else "unknown",
            "scheduled_at": row["scheduled_at"] if "scheduled_at" in row.keys() else "",
            "platform_post_url": row["platform_post_url"] if "platform_post_url" in row.keys() else "",
            "error_message": row["error_message"] if "error_message" in row.keys() else "",
        })
    return posts


async def get_scheduled_posts() -> list[dict]:
    conn = await get_db()
    try:
        cursor = await conn.execute(
            "SELECT platform, video_id, title, views, likes, comments, published_at, thumbnail, collected_at, scheduled_at FROM analytics WHERE post_status = 'scheduled' ORDER BY scheduled_at ASC LIMIT 100"
        )
        rows = await cursor.fetchall()
    except Exception:
        rows = []
    await conn.close()

    return [{
        "platform": r["platform"],
        "title": r["title"],
        "video_id": r["video_id"],
        "scheduled_at": r["scheduled_at"] if "scheduled_at" in r.keys() else "",
    } for r in rows]


async def get_posts_stats(workspace_id: str = "", platform: str = "") -> dict:
    conn = await get_db()
    conditions = ["1=1"]
    params = []

    if workspace_id:
        conditions.append("workspace_id = ?")
        params.append(workspace_id)
    if platform:
        conditions.append("platform = ?")
        params.append(platform)

    where = " AND ".join(conditions)

    cursor = await conn.execute(
        f"SELECT platform, COUNT(*) as total, AVG(views) as avg_views, AVG(likes) as avg_likes, AVG(comments) as avg_comments FROM analytics WHERE {where} GROUP BY platform",
        params,
    )
    rows = await cursor.fetchall()

    # Success rate
    try:
        cursor2 = await conn.execute(
            f"SELECT post_status, COUNT(*) as cnt FROM analytics WHERE {where} GROUP BY post_status",
            params,
        )
        status_rows = await cursor2.fetchall()
    except Exception:
        status_rows = []

    await conn.close()

    platforms = {}
    total_all = 0
    for r in rows:
        platforms[r["platform"]] = {
            "total": r["total"],
            "avg_views": round(r["avg_views"] or 0, 1),
            "avg_likes": round(r["avg_likes"] or 0, 1),
            "avg_comments": round(r["avg_comments"] or 0, 1),
            "success_rate": 100,
        }
        total_all += r["total"]

    status_map = {}
    for s in status_rows:
        status_map[s["post_status"]] = s["cnt"]

    successful = status_map.get("success", 0)
    total_with_status = sum(status_map.values())
    if total_with_status > 0:
        success_rate = round(successful / total_with_status * 100, 1)
        for p in platforms:
            platforms[p]["success_rate"] = success_rate

    return {
        "total": total_all,
        "platforms": platforms,
        "status_breakdown": status_map,
    }


async def record_post_event(
    workspace_id: str,
    platform: str,
    video_id: str,
    title: str,
    status: str = "success",
    post_url: str = "",
    error_msg: str = "",
    scheduled_at: str = "",
):
    try:
        conn = await get_db()
        now = datetime.now(timezone.utc).isoformat()
        # Try with new columns
        try:
            await conn.execute(
                "UPDATE analytics SET post_status = ?, platform_post_url = ?, error_message = ?, scheduled_at = ? WHERE platform = ? AND video_id = ? AND collected_at = (SELECT MAX(collected_at) FROM analytics WHERE platform = ? AND video_id = ?)",
                (status, post_url, error_msg, scheduled_at, platform, video_id, platform, video_id),
            )
        except Exception:
            pass
        # If no existing row, insert new
        await conn.execute(
            "INSERT OR IGNORE INTO analytics (platform, video_id, workspace_id, title, views, likes, comments, published_at, thumbnail, collected_at, post_status, platform_post_url, error_message, scheduled_at) VALUES (?, ?, ?, ?, 0, 0, 0, ?, '', ?, ?, ?, ?, ?)",
            (platform, video_id, workspace_id, title, now, now, status, post_url, error_msg, scheduled_at),
        )
        await conn.commit()
        await conn.close()
    except Exception:
        pass
