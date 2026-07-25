import os
from datetime import datetime
from ..llm.scriptwriter import generate_script
from ..trends.brave import collect_trends_brave


async def generate_multiplatform_metadata(video_theme: str) -> dict:
    script = await generate_script(video_theme)
    trends = await collect_trends_brave()
    trend_tags = [t["title"] for t in trends[:5] if len(t["title"]) < 20]

    return {
        "youtube": {
            "title": f"【{script.get('title', video_theme[:20])}】{video_theme[:30]}",
            "description": f"{script.get('narration', '')}\n\n#ショート動画",
            "tags": trend_tags[:5] + script.get("hashtags", [])[:3],
        },
        "tiktok": {
            "title": f"{script.get('title', video_theme[:15])}",
            "description": f"{video_theme[:50]}",
            "hashtags": [t.replace(" ", "") for t in trend_tags[:3] + script.get("hashtags", [])[:5]],
        },
        "instagram": {
            "title": script.get("title", video_theme[:20]),
            "description": f"{script.get('narration', '')[:100]}",
            "hashtags": [t.replace(" ", "") for t in trend_tags[:3] + script.get("hashtags", [])[:5]],
        },
        "facebook": {
            "title": script.get("title", video_theme[:20]),
            "description": f"{script.get('narration', '')[:200]}",
            "hashtags": trend_tags[:3] + script.get("hashtags", [])[:3],
        },
        "x": {
            "text": f"{script.get('title', video_theme[:15])}\n{script.get('narration', '')[:100]}\n{' '.join('#'+t for t in trend_tags[:3])}",
        },
        "rumble": {
            "title": script.get("title", video_theme[:20]),
            "description": script.get("narration", "")[:300],
            "tags": trend_tags[:3] + script.get("hashtags", [])[:3],
        },
    }


async def publish_to_platforms(
    video_path: str,
    platforms: list[str],
    workspace_id: str,
    add_log_func=None,
) -> dict:
    results = {}
    theme = os.path.basename(video_path).replace(".mp4", "").replace("_", " ")
    meta = await generate_multiplatform_metadata(theme)

    for platform in platforms:
        if add_log_func:
            await add_log_func(workspace_id, "info", "SNS投稿", f"{platform}に投稿中...")

        try:
            if platform == "youtube":
                from .youtube import upload_video
                m = meta.get("youtube", {})
                r = await upload_video(video_path, m.get("title", "Video"), m.get("description", ""), m.get("tags", []), "private")
                results["youtube"] = r

            elif platform == "instagram":
                from .facebook import post_to_facebook
                m = meta.get("instagram", {})
                r = await post_to_facebook(video_path, m.get("title", ""), m.get("description", ""))
                results["instagram"] = r

            elif platform == "facebook":
                from .facebook import post_to_facebook
                m = meta.get("facebook", {})
                r = await post_to_facebook(video_path, m.get("title", ""), m.get("description", ""))
                results["facebook"] = r

            elif platform == "x":
                from .twitter import post_to_twitter
                m = meta.get("x", {})
                r = await post_to_twitter(video_path, m.get("text", video_path))
                results["x"] = r

            elif platform == "rumble":
                from .rumble import post_to_rumble
                m = meta.get("rumble", {})
                r = await post_to_rumble(video_path, m.get("title", ""), m.get("description", ""), m.get("tags", []))
                results["rumble"] = r

            elif platform == "tiktok":
                from .tiktok_manual import get_tiktok_upload_info
                info = await get_tiktok_upload_info(video_path, workspace_id)
                results["tiktok"] = {"success": True, "manual": True, "info": info}

            if add_log_func and results.get(platform, {}).get("success"):
                await add_log_func(workspace_id, "info", "SNS投稿", f"{platform}投稿完了")

        except Exception as e:
            results[platform] = {"success": False, "error": str(e)}
            if add_log_func:
                await add_log_func(workspace_id, "error", "SNS投稿", f"{platform}投稿失敗: {str(e)}")

    return results
