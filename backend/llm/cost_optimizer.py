import json
import hashlib
import time
from pathlib import Path
from datetime import datetime, timezone

CACHE_FILE = Path(__file__).parent.parent / "data" / "deepseek_cache.json"
COST_FILE = Path(__file__).parent.parent / "data" / "api_cost.json"

DEEPSEEK_PRICE_PER_1K_INPUT = 0.00014  # $0.14 per 1M input tokens
DEEPSEEK_PRICE_PER_1K_OUTPUT = 0.00028  # $0.28 per 1M output tokens


def get_cache_key(prompt: str, model: str = "deepseek-chat") -> str:
    return hashlib.md5(f"{model}:{prompt[:200]}".encode()).hexdigest()


def check_cache(prompt: str, max_age_hours: int = 24) -> dict | None:
    if not CACHE_FILE.exists():
        return None
    try:
        with open(CACHE_FILE, "r", encoding="utf-8") as f:
            cache = json.load(f)
    except Exception:
        return None

    key = get_cache_key(prompt)
    entry = cache.get(key)
    if not entry:
        return None

    age_hours = (time.time() - entry["timestamp"]) / 3600
    if age_hours > max_age_hours:
        return None

    return entry["response"]


def save_cache(prompt: str, response: dict):
    CACHE_FILE.parent.mkdir(parents=True, exist_ok=True)
    try:
        with open(CACHE_FILE, "r", encoding="utf-8") as f:
            cache = json.load(f)
    except Exception:
        cache = {}

    cache[get_cache_key(prompt)] = {
        "response": response,
        "timestamp": time.time(),
    }

    # Keep only last 100 entries
    if len(cache) > 100:
        sorted_keys = sorted(cache.keys(), key=lambda k: cache[k]["timestamp"])
        for k in sorted_keys[:len(cache) - 100]:
            del cache[k]

    with open(CACHE_FILE, "w", encoding="utf-8") as f:
        json.dump(cache, f, ensure_ascii=False)


def estimate_cost(input_tokens: int, output_tokens: int) -> float:
    return (input_tokens / 1000) * DEEPSEEK_PRICE_PER_1K_INPUT + (output_tokens / 1000) * DEEPSEEK_PRICE_PER_1K_OUTPUT


def estimate_tokens(text: str) -> int:
    return max(1, len(text) // 2)


def record_cost(input_tokens: int, output_tokens: int):
    COST_FILE.parent.mkdir(parents=True, exist_ok=True)
    cost = estimate_cost(input_tokens, output_tokens)
    try:
        with open(COST_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
    except Exception:
        data = {"total_cost": 0.0, "total_tokens": 0, "daily": {}, "history": []}

    data["total_cost"] += cost
    data["total_tokens"] += input_tokens + output_tokens
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    data["daily"][today] = data["daily"].get(today, 0) + cost
    data["history"].append({
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "input_tokens": input_tokens,
        "output_tokens": output_tokens,
        "cost": cost,
    })

    if len(data["history"]) > 200:
        data["history"] = data["history"][-200:]

    with open(COST_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

    return cost


def get_cost_summary() -> dict:
    try:
        with open(COST_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
    except Exception:
        return {"total_cost": 0.0, "total_tokens": 0, "today_cost": 0.0, "estimated_monthly": 0.0}

    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    today_cost = data.get("daily", {}).get(today, 0)
    return {
        "total_cost": round(data["total_cost"], 4),
        "total_tokens": data["total_tokens"],
        "today_cost": round(today_cost, 4),
        "estimated_monthly": round(data["total_cost"] / max(1, len(data.get("daily", {}))) * 30, 4),
    }
