import json
import os
import urllib.request
import urllib.error
from ..config import load_config, save_config


def get_twitter_auth_url() -> str:
    client_id = os.environ.get("TWITTER_CLIENT_ID", load_config().get("twitter_client_id", ""))
    if not client_id:
        return ""
    redirect = "http://localhost:8899/api/sns/twitter/callback"
    return (
        "https://twitter.com/i/oauth2/authorize"
        f"?response_type=code"
        f"&client_id={client_id}"
        f"&redirect_uri={urllib.request.quote(redirect)}"
        "&scope=tweet.read%20tweet.write%20users.read%20offline.access"
        "&state=state"
        "&code_challenge=challenge"
        "&code_challenge_method=plain"
    )


async def post_to_twitter(
    video_path: str,
    text: str,
) -> dict:
    """Post video to X (Twitter) using API v2."""
    access_token = os.environ.get("TWITTER_ACCESS_TOKEN", load_config().get("twitter_access_token", ""))

    if not access_token:
        return {"success": False, "error": "X(Twitter)アクセストークンが未設定です。設定画面でOAuth認証を行ってください。"}

    if not os.path.exists(video_path):
        return {"success": False, "error": "動画ファイルが見つかりません"}

    try:
        # Step 1: Upload media
        boundary = "----XUpload" + os.urandom(4).hex()
        with open(video_path, "rb") as f:
            video_data = f.read()

        body = (
            f"--{boundary}\r\n"
            f'Content-Disposition: form-data; name="media"; filename="{os.path.basename(video_path)}"\r\n'
            f"Content-Type: video/mp4\r\n\r\n"
        ).encode() + video_data + f"\r\n--{boundary}--\r\n".encode()

        req = urllib.request.Request(
            "https://upload.twitter.com/1.1/media/upload.json?media_category=tweet_video",
            data=body,
            headers={
                "Authorization": f"Bearer {access_token}",
                "Content-Type": f"multipart/form-data; boundary={boundary}",
            },
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=120) as resp:
            media = json.loads(resp.read())
            media_id = media.get("media_id_string", "")

        if not media_id:
            return {"success": False, "error": "メディアアップロード失敗"}

        # Step 2: Create tweet
        tweet_body = json.dumps({
            "text": text[:280],
            "media": {"media_ids": [media_id]},
        }).encode()

        req2 = urllib.request.Request(
            "https://api.twitter.com/2/tweets",
            data=tweet_body,
            headers={
                "Authorization": f"Bearer {access_token}",
                "Content-Type": "application/json",
            },
            method="POST",
        )
        with urllib.request.urlopen(req2, timeout=30) as resp2:
            tweet = json.loads(resp2.read())
            tweet_id = tweet.get("data", {}).get("id", "")
            return {
                "success": True,
                "tweet_id": tweet_id,
                "url": f"https://x.com/i/status/{tweet_id}" if tweet_id else "",
                "platform": "x",
            }

    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", errors="replace") if e.fp else ""
        return {"success": False, "error": f"X API error {e.code}: {body[:200]}"}
    except Exception as e:
        return {"success": False, "error": str(e)}
