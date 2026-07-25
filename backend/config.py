import json
import os
from pathlib import Path

CONFIG_PATH = Path(__file__).parent.parent / "data" / "config.json"


def load_config() -> dict:
    defaults = {
        "blender_path": "",
        "comfyui_path": "",
        "deepseek_api_key": "",
        "trend_refresh_hour": 6,
    }
    if CONFIG_PATH.exists():
        try:
            with open(CONFIG_PATH, "r", encoding="utf-8") as f:
                loaded = json.load(f)
            defaults.update(loaded)
        except Exception:
            pass
    return defaults


def save_config(config: dict):
    CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
    existing = load_config()
    existing.update(config)
    with open(CONFIG_PATH, "w", encoding="utf-8") as f:
        json.dump(existing, f, ensure_ascii=False, indent=2)


def get_blender_path_config() -> str:
    cfg = load_config()
    return cfg.get("blender_path", "")


def get_comfyui_path_config() -> str:
    cfg = load_config()
    return cfg.get("comfyui_path", "")


def get_deepseek_api_key() -> str:
    return os.environ.get("DEEPSEEK_API_KEY", load_config().get("deepseek_api_key", ""))
