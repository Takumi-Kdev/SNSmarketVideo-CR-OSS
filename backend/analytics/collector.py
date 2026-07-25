import json
import urllib.request
import urllib.error
import os
from datetime import datetime, timezone
from ..config import load_config


async def get_youtube_stats(video_id: str) -> dict:
    api_key = os.environ.get("YOUTUBE_API_KEY", load_config().get("youtube_api_key", ""))
    if not api_key:
        return {"error": "YouTube API key not configured"}

    url = (
        f"https://www.googleapis.com/youtube/v3/videos"
        f"?part=statistics,snippet&id={video_id}&key={api_key}"
    )

    try:
        req = urllib.request.Request(url)
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read())

        items = data.get("items", [])
        if not items:
            return {"error": "Video not found"}

        item = items[0]
        stats = item.get("statistics", {})
        snippet = item.get("snippet", {})

        return {
            "video_id": video_id,
            "title": snippet.get("title", ""),
            "views": int(stats.get("viewCount", 0)),
            "likes": int(stats.get("likeCount", 0)),
            "comments": int(stats.get("commentCount", 0)),
            "published_at": snippet.get("publishedAt", ""),
            "thumbnail": snippet.get("thumbnails", {}).get("default", {}).get("url", ""),
            "collected_at": datetime.now(timezone.utc).isoformat(),
        }
    except Exception as e:
        return {"error": str(e)}


async def get_dashboard_summary() -> dict:
    results = {
        "youtube": {"total_views": 0, "total_likes": 0, "video_count": 0, "videos": []},
        "tiktok": {"total_views": 0, "total_likes": 0, "video_count": 0, "videos": []},
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }

    # Load cached analytics data
    from ..database import get_db
    try:
        conn = await get_db()
        cursor = await conn.execute(
            "SELECT platform, video_id, title, views, likes, comments, published_at, thumbnail, collected_at FROM analytics ORDER BY collected_at DESC LIMIT 50"
        )
        rows = await cursor.fetchall()
        await conn.close()

        for row in rows:
            platform = row["platform"]
            video = {
                "video_id": row["video_id"],
                "title": row["title"],
                "views": row["views"],
                "likes": row["likes"],
                "comments": row["comments"],
                "published_at": row["published_at"],
                "thumbnail": row["thumbnail"],
            }
            if platform in results:
                results[platform]["total_views"] += row["views"]
                results[platform]["total_likes"] += row["likes"]
                results[platform]["video_count"] += 1
                results[platform]["videos"].append(video)
    except Exception:
        pass

    # Sort videos by views descending
    for platform in results:
        if isinstance(results[platform], dict) and "videos" in results[platform]:
            results[platform]["videos"] = sorted(
                results[platform]["videos"], key=lambda v: v["views"], reverse=True
            )[:10]

    return results


async def save_analytics(platform: str, video_id: str, title: str, views: int, likes: int, comments: int, published_at: str, thumbnail: str):
    from ..database import get_db
    conn = await get_db()
    now = datetime.now(timezone.utc).isoformat()
    await conn.execute(
        "INSERT OR REPLACE INTO analytics (platform, video_id, title, views, likes, comments, published_at, thumbnail, collected_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (platform, video_id, title, views, likes, comments, published_at, thumbnail, now),
    )
    await conn.commit()
    await conn.close()
