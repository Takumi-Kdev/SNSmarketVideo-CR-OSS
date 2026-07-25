import os
import json
import urllib.request
import urllib.error
from pathlib import Path
from ..config import load_config, save_config

SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]
TOKEN_FILE = Path(__file__).parent.parent.parent / "data" / "youtube_token.json"


def get_auth_url() -> str:
    from ..config import load_config
    client_id = os.environ.get("YOUTUBE_CLIENT_ID", load_config().get("youtube_client_id", ""))
    if not client_id:
        return ""
    redirect = "http://localhost:8899/api/sns/youtube/callback"
    return (
        "https://accounts.google.com/o/oauth2/v2/auth"
        f"?client_id={client_id}"
        f"&redirect_uri={urllib.request.quote(redirect)}"
        "&response_type=code"
        "&scope=https://www.googleapis.com/auth/youtube.upload"
        "&access_type=offline"
        "&prompt=consent"
    )


async def upload_video(
    video_path: str,
    title: str,
    description: str = "",
    tags: list[str] | None = None,
    privacy: str = "private",
) -> dict:
    """Upload video to YouTube using the Data API v3."""
    client_id = os.environ.get("YOUTUBE_CLIENT_ID", load_config().get("youtube_client_id", ""))
    client_secret = os.environ.get("YOUTUBE_CLIENT_SECRET", load_config().get("youtube_client_secret", ""))
    refresh_token = load_config().get("youtube_refresh_token", "")

    if not client_id or not refresh_token:
        return {"success": False, "error": "YouTube API credentials not configured. Set YOUTUBE_CLIENT_ID and authorize."}

    # Get access token
    token_data = json.dumps({
        "client_id": client_id,
        "client_secret": client_secret,
        "refresh_token": refresh_token,
        "grant_type": "refresh_token",
    }).encode()

    try:
        req = urllib.request.Request(
            "https://oauth2.googleapis.com/token",
            data=token_data,
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=15) as resp:
            token = json.loads(resp.read())
            access_token = token.get("access_token", "")
    except Exception as e:
        return {"success": False, "error": f"Token refresh failed: {str(e)}"}

    if not access_token:
        return {"success": False, "error": "Failed to get access token"}

    # Upload video metadata
    snippet = {
        "snippet": {
            "title": title[:100],
            "description": description[:5000],
            "tags": tags or [],
            "categoryId": "22",
        },
        "status": {
            "privacyStatus": privacy,
            "madeForKids": False,
        },
    }

    # Use resumable upload
    boundary = "-------314159265358979323846"
    metadata_body = json.dumps(snippet)

    if not os.path.exists(video_path):
        return {"success": False, "error": "Video file not found"}

    with open(video_path, "rb") as f:
        video_data = f.read()

    body = (
        f"--{boundary}\r\n"
        "Content-Type: application/json; charset=UTF-8\r\n\r\n"
        f"{metadata_body}\r\n"
        f"--{boundary}\r\n"
        "Content-Type: video/*\r\n\r\n"
    ).encode() + video_data + f"\r\n--{boundary}--\r\n".encode()

    try:
        req = urllib.request.Request(
            "https://www.googleapis.com/upload/youtube/v3/videos?part=snippet,status",
            data=body,
            headers={
                "Authorization": f"Bearer {access_token}",
                "Content-Type": f"multipart/related; boundary={boundary}",
            },
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=300) as resp:
            result = json.loads(resp.read())
            return {
                "success": True,
                "video_id": result.get("id", ""),
                "url": f"https://www.youtube.com/watch?v={result.get('id', '')}",
            }
    except urllib.error.HTTPError as e:
        error_body = e.read().decode("utf-8", errors="replace") if e.fp else ""
        return {"success": False, "error": f"YouTube API error: {e.code} - {error_body[:300]}"}
    except Exception as e:
        return {"success": False, "error": str(e)}


def save_youtube_token(code: str) -> dict:
    """Exchange authorization code for refresh token."""
    client_id = os.environ.get("YOUTUBE_CLIENT_ID", load_config().get("youtube_client_id", ""))
    client_secret = os.environ.get("YOUTUBE_CLIENT_SECRET", load_config().get("youtube_client_secret", ""))

    token_data = json.dumps({
        "client_id": client_id,
        "client_secret": client_secret,
        "code": code,
        "grant_type": "authorization_code",
        "redirect_uri": "http://localhost:8899/api/sns/youtube/callback",
    }).encode()

    try:
        req = urllib.request.Request(
            "https://oauth2.googleapis.com/token",
            data=token_data,
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=15) as resp:
            token = json.loads(resp.read())
            if "refresh_token" in token:
                save_config({"youtube_refresh_token": token["refresh_token"]})
                return {"success": True, "message": "YouTube authorization complete"}
            return {"success": False, "error": "No refresh_token in response"}
    except urllib.error.HTTPError as e:
        return {"success": False, "error": f"Token exchange failed: {e.code}"}
    except Exception as e:
        return {"success": False, "error": str(e)}
