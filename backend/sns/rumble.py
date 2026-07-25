import os
import json
import urllib.request
import urllib.error
from datetime import datetime
from ..config import load_config, save_config

# Encryption utilities
def _get_cipher():
    from cryptography.fernet import Fernet
    key = load_config().get("encryption_key", "")
    if not key:
        from cryptography.fernet import Fernet as F
        key = F.generate_key().decode()
        save_config({"encryption_key": key})
    return Fernet(key.encode() if isinstance(key, str) else key)


def _encrypt(text: str) -> str:
    try:
        from cryptography.fernet import Fernet
        return _get_cipher().encrypt(text.encode()).decode()
    except ImportError:
        return text


def _decrypt(text: str) -> str:
    try:
        from cryptography.fernet import Fernet
        return _get_cipher().decrypt(text.encode()).decode()
    except ImportError:
        return text


async def post_to_rumble(
    video_path: str,
    title: str,
    description: str,
    tags: list[str],
    privacy: str = "public",
    headless: bool = True,
) -> dict:
    """Post video to Rumble using Playwright browser automation."""
    try:
        from playwright.async_api import async_playwright
    except ImportError:
        return {"success": False, "error": "Playwrightが未インストールです。pip install playwright && playwright install を実行してください。"}

    config = load_config()
    rumble_email = os.environ.get("RUMBLE_EMAIL", config.get("rumble_email", ""))
    rumble_password_enc = config.get("rumble_password_enc", "")
    rumble_password = _decrypt(rumble_password_enc) if rumble_password_enc else ""

    if not rumble_email or not rumble_password:
        return {"success": False, "error": "Rumbleログイン情報が未設定です。設定画面でメールアドレスとパスワードを設定してください。"}

    for attempt in range(3):
        try:
            async with async_playwright() as p:
                browser = await p.chromium.launch(headless=headless)
                context = await browser.new_context()
                page = await context.new_page()

                # Login
                await page.goto("https://rumble.com/login", wait_until="networkidle", timeout=30000)
                await page.fill('input[name="email"]', rumble_email)
                await page.fill('input[name="password"]', rumble_password)
                await page.click('button[type="submit"]')
                await page.wait_for_timeout(3000)

                # Check login success
                if "login" in page.url.lower():
                    await browser.close()
                    return {"success": False, "error": "ログイン失敗。メールアドレスまたはパスワードが間違っています。"}

                # Go to upload page
                await page.goto("https://rumble.com/upload", wait_until="networkidle", timeout=30000)

                # Upload file
                file_input = page.locator('input[type="file"]')
                if await file_input.count() > 0:
                    await file_input.set_input_files(video_path)
                else:
                    await page.locator('input[name="file"]').set_input_files(video_path)

                await page.wait_for_timeout(5000)

                # Fill title
                await page.fill('input[name="title"]', title[:100])
                # Fill description
                desc_area = page.locator('textarea[name="description"]')
                if await desc_area.count() > 0:
                    await desc_area.fill(description[:500])
                # Fill tags
                tags_input = page.locator('input[name="tags"]')
                if await tags_input.count() > 0:
                    await tags_input.fill(", ".join(tags[:10]))

                # Set privacy
                if privacy != "public":
                    privacy_select = page.locator('select[name="privacy"]')
                    if await privacy_select.count() > 0:
                        await privacy_select.select_option(privacy)

                # Click publish
                submit_btn = page.locator('button:has-text("Publish")')
                if await submit_btn.count() > 0:
                    await submit_btn.click()
                else:
                    await page.locator('button[type="submit"]').click()

                await page.wait_for_timeout(8000)
                video_url = page.url

                await browser.close()

                return {
                    "success": True,
                    "url": video_url,
                    "platform": "rumble",
                    "posted_at": datetime.now().isoformat(),
                }

        except Exception as e:
            if attempt < 2:
                await __import__("asyncio").sleep(3)
                continue
            return {"success": False, "error": f"Rumble投稿失敗 (試行{attempt+1}/3): {str(e)}"}

    return {"success": False, "error": "Rumble投稿: 最大試行回数を超えました。手動でアップロードしてください。"}


def save_rumble_credentials(email: str, password: str):
    save_config({
        "rumble_email": email,
        "rumble_password_enc": _encrypt(password),
    })
    return {"status": "ok", "message": "Rumbleログイン情報を保存しました"}
