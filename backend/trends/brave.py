import json
import urllib.request
import urllib.error
from datetime import datetime, timezone
from ..config import load_config

BRAVE_API_URL = "https://api.search.brave.com/res/v1/web/search"


def get_brave_api_key() -> str:
    import os
    return os.environ.get("BRAVE_API_KEY", load_config().get("brave_api_key", ""))


async def collect_trends_brave() -> list[dict]:
    """Collect trending topics using Brave Search API."""
    api_key = get_brave_api_key()
    if not api_key:
        return await _fallback_collect()

    results = []
    queries = ["トレンド 話題", "今日のニュース", "流行 2026", "バズ 日本"]

    for query in queries:
        try:
            params = f"q={urllib.request.quote(query)}&country=JP&search_lang=jp&freshness=pw&count=5"
            url = f"{BRAVE_API_URL}?{params}"

            req = urllib.request.Request(url, headers={
                "Accept": "application/json",
                "Accept-Encoding": "gzip",
                "X-Subscription-Token": api_key,
            })

            with urllib.request.urlopen(req, timeout=15) as resp:
                data = json.loads(resp.read())

            for result in data.get("web", {}).get("results", [])[:5]:
                results.append({
                    "title": result.get("title", ""),
                    "description": result.get("description", "")[:200],
                    "url": result.get("url", ""),
                    "traffic": 0,
                    "pub_date": result.get("age", datetime.now(timezone.utc).isoformat()),
                    "source": "brave_search",
                    "collected_at": datetime.now(timezone.utc).isoformat(),
                })

        except urllib.error.HTTPError as e:
            if e.code == 401:
                continue
        except Exception:
            continue

    if not results:
        return await _fallback_collect()

    # Sentiment and category
    for r in results:
        r["sentiment"] = _sentiment(r["title"])
        r["category"] = _category(r["title"])

    return results[:20]


async def _fallback_collect() -> list[dict]:
    """Fallback: pytrends or RSS."""
    results = []
    # Try pytrends
    try:
        from pytrends.request import TrendReq
        pytrends = TrendReq(hl="ja-JP", tz=540)
        trending = pytrends.trending_searches(pn="japan")
        if trending is not None and not trending.empty:
            for _, row in trending.head(20).iterrows():
                results.append({
                    "title": str(row.iloc[0]),
                    "description": "",
                    "url": "",
                    "traffic": 0,
                    "pub_date": datetime.now(timezone.utc).isoformat(),
                    "source": "pytrends",
                    "collected_at": datetime.now(timezone.utc).isoformat(),
                })
    except ImportError:
        pass
    except Exception:
        pass

    # Try RSS
    if not results:
        try:
            rss_url = "https://trends.google.com/trending/rss?geo=JP"
            req = urllib.request.Request(rss_url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=15) as resp:
                data = resp.read().decode("utf-8", errors="replace")
                import xml.etree.ElementTree as ET
                root = ET.fromstring(data)
                for item in root.findall(".//item"):
                    title = item.find("title")
                    desc = item.find("description")
                    pubdate = item.find("pubDate")
                    if title is not None and title.text:
                        results.append({
                            "title": title.text,
                            "description": desc.text if desc is not None else "",
                            "url": "",
                            "traffic": 0,
                            "pub_date": pubdate.text if pubdate is not None else "",
                            "source": "google_rss",
                            "collected_at": datetime.now(timezone.utc).isoformat(),
                        })
        except Exception:
            pass

    for r in results:
        r["sentiment"] = _sentiment(r["title"])
        r["category"] = _category(r["title"])

    return results[:20]


def _sentiment(text: str) -> str:
    pos = ["記念", "感謝", "おめでとう", "記録", "祝", "人気", "注目", "発見", "新", "最高", "優勝"]
    neg = ["事故", "死亡", "地震", "炎上", "批判", "問題", "不祥", "辞任", "敗北", "倒産"]
    t = text.lower()
    for w in pos:
        if w in t:
            return "positive"
    for w in neg:
        if w in t:
            return "negative"
    return "neutral"


def _category(text: str) -> str:
    cats = {
        "technology": ["AI", "テクノロジー", "アプリ", "ソフト", "SNS", "スマホ", "iPhone", "Google", "Apple"],
        "entertainment": ["映画", "ドラマ", "アニメ", "ゲーム", "音楽", "歌手", "俳優", "テレビ"],
        "sports": ["野球", "サッカー", "大谷", "五輪", "W杯", "優勝", "チーム", "スポーツ"],
        "politics": ["選挙", "首相", "大臣", "国会", "政党", "政策"],
        "economy": ["株", "円", "ドル", "経済", "ビジネス", "企業"],
    }
    for cat, keywords in cats.items():
        for kw in keywords:
            if kw in text:
                return cat
    return "other"
