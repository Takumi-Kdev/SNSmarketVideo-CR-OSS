import json
import urllib.request
import urllib.error
from ..config import get_deepseek_api_key

DEEPSEEK_API_URL = "https://api.deepseek.com/v1/chat/completions"

SYSTEM_PROMPT = """あなたは動画制作ディレクターです。ユーザーの指示を解析し、以下のJSON形式で具体的な映像要素を出力してください。

出力JSON形式:
{
  "scene_description": "シーンの簡単な説明",
  "subject": "キャラクターやオブジェクト (例: cat, robot, person)",
  "action": "動作 (例: jump, walk, wave, idle, dance)",
  "style": "映像スタイル (3d, 2d, telop)",
  "bgm_mood": "BGMの雰囲気 (例: pop, techno, calm, energetic)",
  "narration": "ナレーション/テロップ本文 (50文字以内)",
  "duration_seconds": 10,
  "color_scheme": "配色 (例: warm, cool, dark, bright)",
  "camera_movement": "カメラワーク (例: static, pan, zoom)"
}

必ず有効なJSONのみを出力してください。説明文は不要です。"""


async def analyze_command(command: str, workspace_settings: str = "") -> dict:
    """Analyze a natural language command and return structured JSON for video generation."""
    api_key = get_deepseek_api_key()

    if not api_key:
        # Fallback: basic rule-based parsing
        return _rule_based_parse(command)

    try:
        body = json.dumps({
            "model": "deepseek-chat",
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": f"指示: {command}\n\nワークスペース設定: {workspace_settings}"},
            ],
            "temperature": 0.7,
            "max_tokens": 500,
            "response_format": {"type": "json_object"},
        }).encode("utf-8")

        req = urllib.request.Request(DEEPSEEK_API_URL, data=body, headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
        })

        with urllib.request.urlopen(req, timeout=30) as resp:
            result = json.loads(resp.read())
            content = result["choices"][0]["message"]["content"]
            return json.loads(content)

    except urllib.error.HTTPError as e:
        if e.code == 401:
            return {"error": "APIキーが無効です", "fallback": True}
        return _rule_based_parse(command)
    except Exception as e:
        return {"error": str(e), "fallback": True, **_rule_based_parse(command)}


def _rule_based_parse(command: str) -> dict:
    """Simple rule-based command parser as fallback when API is unavailable."""
    data = {
        "scene_description": command[:100],
        "subject": "character",
        "action": "idle",
        "style": "telop",
        "bgm_mood": "calm",
        "narration": command[:50],
        "duration_seconds": 5,
        "color_scheme": "bright",
        "camera_movement": "static",
    }

    if any(w in command for w in ["3D", "3d", "アニメ", "blender", "Blender", "モデル", "キャラクター"]):
        data["style"] = "3d"

    if any(w in command for w in ["跳", "跳ね", "ジャンプ", "jump", "bounce", "はね"]):
        data["action"] = "jump"
    elif any(w in command for w in ["歩", "walk", "走", "run"]):
        data["action"] = "walk"
    elif any(w in command for w in ["踊", "ダンス", "dance"]):
        data["action"] = "dance"
    elif any(w in command for w in ["手を振", "wave"]):
        data["action"] = "wave"

    if any(w in command for w in ["猫", "ねこ", "cat"]):
        data["subject"] = "cat"
    elif any(w in command for w in ["ロボット", "robot"]):
        data["subject"] = "robot"

    if any(w in command for w in ["テクノ", "techno"]):
        data["bgm_mood"] = "techno"
    elif any(w in command for w in ["ポップ", "pop", "明る"]):
        data["bgm_mood"] = "pop"
    elif any(w in command for w in ["落ち着", "calm", "静か"]):
        data["bgm_mood"] = "calm"
    elif any(w in command for w in ["激", "energetic", "アップテンポ"]):
        data["bgm_mood"] = "energetic"

    count_match = __import__("re").search(r'(\d+)\s*(秒|second)', command.lower())
    if count_match:
        data["duration_seconds"] = int(count_match.group(1))

    data["narration"] = command.replace("作って", "").replace("ください", "").strip()[:50]

    return data
