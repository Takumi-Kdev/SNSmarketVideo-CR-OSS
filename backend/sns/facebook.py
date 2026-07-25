import json
import os
import urllib.request
import urllib.error
from ..config import load_config, save_config


async def post_to_facebook(
    video_path: str,
    title: str,
    description: str,
    privacy: str = "public",
) -> dict:
    """Post video to Facebook using Graph API."""
    access_token = os.environ.get("FACEBOOK_ACCESS_TOKEN", load_config().get("facebook_access_token", ""))
    page_id = load_config().get("facebook_page_id", "")

    if not access_token:
        return {"success": False, "error": "Facebookアクセストークンが未設定です。設定画面でOAuth認証を行ってください。"}

    target_id = page_id or "me"
    url = f"https://graph.facebook.com/v18.0/{target_id}/videos"

    if not os.path.exists(video_path):
        return {"success": False, "error": "動画ファイルが見つかりません"}

    boundary = "----FBUpload" + os.urandom(4).hex()
    with open(video_path, "rb") as f:
        video_data = f.read()

    body = (
        f"--{boundary}\r\n"
        f'Content-Disposition: form-data; name="title"\r\n\r\n{title[:100]}\r\n'
        f"--{boundary}\r\n"
        f'Content-Disposition: form-data; name="description"\r\n\r\n{description[:500]}\r\n'
        f"--{boundary}\r\n"
        f'Content-Disposition: form-data; name="source"; filename="{os.path.basename(video_path)}"\r\n'
        f"Content-Type: video/mp4\r\n\r\n"
    ).encode() + video_data + f"\r\n--{boundary}--\r\n".encode()

    try:
        req = urllib.request.Request(
            f"{url}?access_token={access_token}",
            data=body,
            headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=120) as resp:
            result = json.loads(resp.read())
            if "id" in result:
                return {"success": True, "video_id": result["id"], "platform": "facebook"}
            return {"success": False, "error": str(result)}
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", errors="replace") if e.fp else ""
        return {"success": False, "error": f"Facebook API error {e.code}: {body[:200]}"}
    except Exception as e:
        return {"success": False, "error": str(e)}


def get_facebook_auth_url() -> str:
    client_id = os.environ.get("FACEBOOK_APP_ID", load_config().get("facebook_app_id", ""))
    if not client_id:
        return ""
    redirect = "http://localhost:8899/api/sns/facebook/callback"
    return (
        "https://www.facebook.com/v18.0/dialog/oauth"
        f"?client_id={client_id}"
        f"&redirect_uri={urllib.request.quote(redirect)}"
        "&scope=pages_manage_posts,pages_read_engagement,pages_show_list"
        "&response_type=code"
    )


def exchange_facebook_token(code: str) -> dict:
    client_id = os.environ.get("FACEBOOK_APP_ID", load_config().get("facebook_app_id", ""))
    client_secret = os.environ.get("FACEBOOK_APP_SECRET", load_config().get("facebook_app_secret", ""))
    redirect = "http://localhost:8899/api/sns/facebook/callback"

    url = (
        "https://graph.facebook.com/v18.0/oauth/access_token"
        f"?client_id={client_id}"
        f"&client_secret={client_secret}"
        f"&redirect_uri={urllib.request.quote(redirect)}"
        f"&code={code}"
    )

    try:
        req = urllib.request.Request(url)
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read())
            if "access_token" in data:
                save_config({
                    "facebook_access_token": data["access_token"],
                })
                return {"success": True, "message": "Facebook認証完了"}
            return {"success": False, "error": str(data)}
    except Exception as e:
        return {"success": False, "error": str(e)}
