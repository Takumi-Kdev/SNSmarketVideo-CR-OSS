import json
import os
import urllib.request
import urllib.error
from ..config import load_config, save_config


async def get_tiktok_upload_info(video_path: str, workspace_id: str) -> dict:
    """Generate TikTok manual upload helper information."""
    from ..llm.scriptwriter import generate_script
    from ..trends.brave import collect_trends_brave

    theme = os.path.basename(video_path).replace(".mp4", "").replace("_", " ")
    script = await generate_script(theme, "bright")
    trends = await collect_trends_brave()
    trend_tags = [t["title"].replace(" ", "") for t in trends[:5] if len(t["title"]) < 15]

    return {
        "video_path": video_path,
        "title": script.get("title", theme[:20]),
        "description": script.get("narration", "")[:100],
        "hashtags": [f"#{t}" for t in trend_tags[:3] + script.get("hashtags", [])[:5]],
        "platform": "tiktok",
        "upload_steps": [
            "1. TikTokアプリを開く",
            "2. 「+」ボタンでアップロード画面を開く",
            "3. 上記の動画ファイルを選択",
            "4. タイトルとハッシュタグをコピーして貼り付け",
            "5. 「投稿」をタップ",
        ],
    }


def mark_tiktok_posted(workspace_id: str, video_path: str):
    """Mark a video as posted to TikTok (manual tracking)."""
    record = load_config()
    tiktok_posts = record.get("tiktok_posts", {})
    tiktok_posts[video_path] = {"workspace_id": workspace_id, "posted_at": __import__("datetime").datetime.now().isoformat()}
    record["tiktok_posts"] = tiktok_posts
    save_config(record)
    return {"status": "ok", "message": "TikTok投稿完了として記録しました"}


def get_tiktok_post_status(video_path: str) -> dict:
    record = load_config()
    posts = record.get("tiktok_posts", {})
    return {"posted": video_path in posts, "info": posts.get(video_path)}
