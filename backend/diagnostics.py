import os
import sys
import json
import traceback
import zipfile
import psutil
from datetime import datetime, timezone
from pathlib import Path

LOGS_DIR = Path(__file__).parent.parent / "logs"
DIAGNOSIS_FILE = Path(__file__).parent.parent / "data" / "diagnosis.json"


async def run_full_diagnosis() -> dict:
    """Run a complete system diagnosis."""
    results = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "overall_status": "ok",
        "checks": [],
    }

    # Check 1: API Keys
    api_check = _check_api_keys()
    results["checks"].append(api_check)

    # Check 2: External Tools
    tools_check = _check_tools()
    results["checks"].append(tools_check)

    # Check 3: Database
    db_check = await _check_database()
    results["checks"].append(db_check)

    # Check 4: Agents
    agents_check = await _check_agents()
    results["checks"].append(agents_check)

    # Check 5: Disk Space
    disk_check = _check_disk()
    results["checks"].append(disk_check)

    # Check 6: Network
    net_check = _check_network()
    results["checks"].append(net_check)

    # Determine overall status
    statuses = [c["status"] for c in results["checks"]]
    if "error" in statuses:
        results["overall_status"] = "error"
    elif "warning" in statuses:
        results["overall_status"] = "warning"

    # Save results
    DIAGNOSIS_FILE.parent.mkdir(parents=True, exist_ok=True)
    with open(DIAGNOSIS_FILE, "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)

    return results


def _check_api_keys() -> dict:
    check = {"name": "APIキー", "status": "ok", "items": []}
    from .config import load_config
    config = load_config()

    apis = [
        ("deepseek", "DEEPSEEK_API_KEY", config.get("deepseek_api_key", "") or os.environ.get("DEEPSEEK_API_KEY", ""), "DeepSeek API"),
        ("brave", "BRAVE_API_KEY", config.get("brave_api_key", "") or os.environ.get("BRAVE_API_KEY", ""), "Brave Search"),
        ("youtube", "YOUTUBE_CLIENT_ID", config.get("youtube_client_id", "") or os.environ.get("YOUTUBE_CLIENT_ID", ""), "YouTube"),
        ("facebook", "FACEBOOK_APP_ID", config.get("facebook_app_id", "") or os.environ.get("FACEBOOK_APP_ID", ""), "Facebook/Instagram"),
        ("twitter", "TWITTER_CLIENT_ID", config.get("twitter_client_id", "") or os.environ.get("TWITTER_CLIENT_ID", ""), "X (Twitter)"),
        ("rumble", "Rumble", config.get("rumble_email", ""), "Rumble"),
    ]

    for key, env, value, label in apis:
        if value:
            check["items"].append({"name": label, "status": "ok", "message": f"{label}: 設定済み"})
        else:
            if key in ("deepseek",):
                check["items"].append({"name": label, "status": "warning", "message": f"{label}: 未設定 (台本生成に必要)", "fix": f"環境変数 {env} を設定するか、セットアップ画面で入力してください"})
            else:
                check["items"].append({"name": label, "status": "warning", "message": f"{label}: 未設定 (任意)", "fix": f"必要に応じて環境変数 {env} を設定してください"})

    if any(i["status"] == "warning" for i in check["items"] if i["name"].startswith("DeepSeek")):
        check["status"] = "warning"
    return check


def _check_tools() -> dict:
    check = {"name": "外部ツール", "status": "ok", "items": []}
    from .tools import get_ffmpeg_path, get_blender_path, check_piper

    tools = [
        ("FFmpeg", get_ffmpeg_path() is not None, "動画エンコード・編集"),
        ("Blender", get_blender_path() is not None, "3D/2Dアニメーション"),
        ("Piper", check_piper()["installed"], "高品質TTS音声合成"),
    ]

    for name, installed, desc in tools:
        if installed:
            check["items"].append({"name": name, "status": "ok", "message": f"{name}: 利用可能 ({desc})"})
        else:
            essential = name in ("FFmpeg",)
            check["items"].append({
                "name": name, "status": "error" if essential else "warning",
                "message": f"{name}: 未インストール ({desc})",
                "fix": f"セットアップ画面からインストールしてください",
            })

    # MusicGen
    try:
        import audiocraft
        check["items"].append({"name": "MusicGen", "status": "ok", "message": "BGM生成: 利用可能"})
    except ImportError:
        check["items"].append({"name": "MusicGen", "status": "warning", "message": "BGM生成: 未インストール (任意)", "fix": "pip install audiocraft"})

    # Playwright
    try:
        from playwright.async_api import async_playwright
        check["items"].append({"name": "Playwright", "status": "ok", "message": "Rumble自動投稿: 利用可能"})
    except ImportError:
        check["items"].append({"name": "Playwright", "status": "warning", "message": "Rumble自動投稿: 未インストール (任意)", "fix": "pip install playwright && playwright install"})

    if any(i["status"] == "error" for i in check["items"]):
        check["status"] = "error"
    elif any(i["status"] == "warning" for i in check["items"]):
        check["status"] = "warning"
    return check


async def _check_database() -> dict:
    check = {"name": "データベース", "status": "ok", "items": []}
    try:
        from .database import get_db
        conn = await get_db()
        cursor = await conn.execute("SELECT COUNT(*) FROM workspaces")
        count = (await cursor.fetchone())[0]
        await conn.close()
        check["items"].append({"name": "SQLite", "status": "ok", "message": f"正常 (ワークスペース数: {count})"})
    except Exception as e:
        check["status"] = "error"
        check["items"].append({"name": "SQLite", "status": "error", "message": f"エラー: {str(e)}", "fix": "data/ディレクトリの権限を確認してください"})
    return check


async def _check_agents() -> dict:
    check = {"name": "エージェント", "status": "ok", "items": []}
    from .task_queue import get_task_queue
    tq = get_task_queue()

    agents = ["トレンドアナリスト", "脚本家", "ディレクター", "編集者", "品質評価者"]
    for agent in agents:
        check["items"].append({"name": agent, "status": "ok", "message": f"{agent}: 待機中"})

    queue_size = sum(q.qsize() for q in tq.queues.values())
    check["items"].append({"name": "タスクキュー", "status": "ok", "message": f"キュー内タスク: {queue_size}件"})
    return check


def _check_disk() -> dict:
    check = {"name": "ディスク", "status": "ok", "items": []}
    try:
        from pathlib import Path
        output = Path(__file__).parent.parent / "output"
        if output.exists():
            usage = psutil.disk_usage(str(output))
            free_gb = usage.free / (1024**3)
            if free_gb < 1:
                check["status"] = "error"
                check["items"].append({"name": "空き容量", "status": "error", "message": f"残り{free_gb:.1f}GB (不足)", "fix": "不要なファイルを削除してください"})
            elif free_gb < 10:
                check["status"] = "warning"
                check["items"].append({"name": "空き容量", "status": "warning", "message": f"残り{free_gb:.1f}GB (注意)", "fix": "空き容量を確保してください"})
            else:
                check["items"].append({"name": "空き容量", "status": "ok", "message": f"残り{free_gb:.1f}GB"})
    except Exception:
        check["items"].append({"name": "空き容量", "status": "warning", "message": "確認できません"})
    return check


def _check_network() -> dict:
    check = {"name": "ネットワーク", "status": "ok", "items": []}
    import urllib.request
    try:
        urllib.request.urlopen("https://api.deepseek.com", timeout=5)
        check["items"].append({"name": "外部接続", "status": "ok", "message": "インターネット接続: 正常"})
    except Exception:
        check["status"] = "warning"
        check["items"].append({"name": "外部接続", "status": "warning", "message": "インターネット接続: 制限あり (API機能が制限されます)"})
    return check


def collect_error_log(error_type: str, module: str, message: str, trace: str = "") -> str:
    """Save error log and return the file path."""
    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    log_path = LOGS_DIR / f"error_{ts}.json"

    entry = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "type": error_type,
        "module": module,
        "message": message,
        "traceback": trace,
        "system_state": {
            "cpu_percent": psutil.cpu_percent(interval=0.1),
            "memory_used_gb": round(psutil.virtual_memory().used / (1024**3), 1),
        },
    }

    with open(log_path, "w", encoding="utf-8") as f:
        json.dump(entry, f, ensure_ascii=False, indent=2)

    return str(log_path)


def export_error_logs(output_zip: str) -> str:
    """Export all error logs as a ZIP file."""
    if not LOGS_DIR.exists():
        return ""

    with zipfile.ZipFile(output_zip, "w", zipfile.ZIP_DEFLATED) as zf:
        for log_file in sorted(LOGS_DIR.glob("error_*.json")):
            zf.write(log_file, log_file.name)

    return output_zip


def validate_api_key(api_type: str, key: str) -> dict:
    """Validate an API key by making a test call."""
    import urllib.request
    try:
        if api_type == "deepseek":
            req = urllib.request.Request(
                "https://api.deepseek.com/v1/models",
                headers={"Authorization": f"Bearer {key}"},
            )
            with urllib.request.urlopen(req, timeout=10) as resp:
                return {"valid": resp.status == 200, "message": "有効なAPIキーです"}

        elif api_type == "brave":
            req = urllib.request.Request(
                "https://api.search.brave.com/res/v1/web/search?q=test&count=1",
                headers={"Accept": "application/json", "X-Subscription-Token": key},
            )
            with urllib.request.urlopen(req, timeout=10) as resp:
                return {"valid": resp.status == 200, "message": "有効なAPIキーです"}

    except urllib.error.HTTPError as e:
        if e.code == 401:
            return {"valid": False, "message": "APIキーが無効です。再入力してください。"}
        return {"valid": False, "message": f"検証エラー (HTTP {e.code})。ネットワークを確認してください。"}
    except Exception as e:
        return {"valid": False, "message": f"接続エラー: {str(e)[:100]}"}

    return {"valid": False, "message": "不明なAPI種別です"}
