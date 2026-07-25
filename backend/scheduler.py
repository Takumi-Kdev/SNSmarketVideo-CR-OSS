import asyncio
import json
import os
import urllib.request
import urllib.error
from datetime import datetime, timezone
from pathlib import Path
from .config import load_config, save_config

TRENDS_FILE = Path(__file__).parent.parent / "data" / "trends.json"

_trends_cache: list[dict] = []


async def collect_trends() -> list[dict]:
    """Collect trending topics using Brave Search API or fallbacks."""
    from .trends.brave import collect_trends_brave
    global _trends_cache

    # Try Brave API first, then fallback
    results = await collect_trends_brave()

    _trends_cache = results
    TRENDS_FILE.parent.mkdir(parents=True, exist_ok=True)
    with open(TRENDS_FILE, "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)

    return results


def get_cached_trends() -> list[dict]:
    global _trends_cache
    if _trends_cache:
        return _trends_cache
    if TRENDS_FILE.exists():
        try:
            with open(TRENDS_FILE, "r", encoding="utf-8") as f:
                _trends_cache = json.load(f)
        except Exception:
            pass
    return _trends_cache


def _simple_sentiment(text: str) -> str:
    positive = ["記念", "感謝", "おめでとう", "記録", "祝", "快挙", "人気", "注目", "発見", "新"]
    negative = ["事故", "死亡", "地震", "炎上", "批判", "問題", "不祥", "辞任", "倒産", "敗北"]
    text_lower = text.lower()
    for w in positive:
        if w in text_lower:
            return "positive"
    for w in negative:
        if w in text_lower:
            return "negative"
    return "neutral"


def _categorize(text: str) -> str:
    cats = {
        "technology": ["AI", "テクノロジー", "アプリ", "ソフト", "SNS", "スマホ", "iPhone", "Google", "Apple"],
        "entertainment": ["映画", "ドラマ", "アニメ", "ゲーム", "音楽", "歌手", "俳優"],
        "sports": ["野球", "サッカー", "大谷", "五輪", "W杯", "優勝", "チーム"],
        "politics": ["選挙", "首相", "大臣", "国会", "政党", "政策"],
        "economy": ["株", "円", "ドル", "経済", "ビジネス", "企業"],
    }
    for cat, keywords in cats.items():
        for kw in keywords:
            if kw in text:
                return cat
    return "other"


async def start_scheduler(broadcast_func=None):
    """Start the trend collection scheduler."""
    config = load_config()
    hour = config.get("trend_refresh_hour", 6)

    async def _run():
        while True:
            now = datetime.now()
            target = now.replace(hour=hour, minute=0, second=0, microsecond=0)
            if now > target:
                target = target.replace(day=now.day + 1) if now.day < 28 else target.replace(day=1, month=now.month + 1 if now.month < 12 else 1, year=now.year + 1 if now.month == 12 else now.year)
            wait = (target - now).total_seconds()
            await asyncio.sleep(wait)
            try:
                trends = await collect_trends()
                if broadcast_func:
                    await broadcast_func({
                        "type": "trends_updated",
                        "count": len(trends),
                    })
            except Exception:
                pass

    asyncio.create_task(_run())
    # Initial collection
    asyncio.create_task(collect_trends())
