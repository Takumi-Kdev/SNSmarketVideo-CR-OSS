import json
import urllib.request
import urllib.error
from ..config import get_deepseek_api_key

SCRIPTWRITER_PROMPT = """あなたはプロの脚本家です。与えられたテーマに基づいて、30秒のショート動画用のナレーション台本を生成してください。

出力JSON形式:
{
  "title": "動画タイトル (20文字以内)",
  "narration": "ナレーション本文 (100文字以内、自然な話し言葉)",
  "tone": "トーン (bright/serious/emotional/calm/exciting)",
  "hashtags": ["タグ1", "タグ2", "タグ3"]
}

必ず有効なJSONのみを出力してください。"""


async def generate_script(theme: str, tone_preference: str = "bright") -> dict:
    """Generate narration script using DeepSeek API."""
    api_key = get_deepseek_api_key()

    if not api_key:
        return _simple_script(theme, tone_preference)

    for attempt in range(3):
        try:
            body = json.dumps({
                "model": "deepseek-chat",
                "messages": [
                    {"role": "system", "content": SCRIPTWRITER_PROMPT},
                    {"role": "user", "content": f"テーマ: {theme}\n希望トーン: {tone_preference}"},
                ],
                "temperature": 0.8,
                "max_tokens": 300,
                "response_format": {"type": "json_object"},
            }).encode("utf-8")

            req = urllib.request.Request(
                "https://api.deepseek.com/v1/chat/completions",
                data=body,
                headers={
                    "Content-Type": "application/json",
                    "Authorization": f"Bearer {api_key}",
                },
            )

            with urllib.request.urlopen(req, timeout=30) as resp:
                result = json.loads(resp.read())
                content = result["choices"][0]["message"]["content"]
                return json.loads(content)

        except urllib.error.HTTPError as e:
            if e.code == 429:
                await __import__("asyncio").sleep(2 ** attempt)
                continue
            break
        except Exception:
            if attempt < 2:
                await __import__("asyncio").sleep(2 ** attempt)
                continue
            break

    return _simple_script(theme, tone_preference)


def _simple_script(theme: str, tone: str) -> dict:
    t = theme[:30]
    return {
        "title": t,
        "narration": f"今回は{t}についてご紹介します。ぜひ最後までご覧ください。",
        "tone": tone,
        "hashtags": ["ショート動画", "紹介"],
    }
