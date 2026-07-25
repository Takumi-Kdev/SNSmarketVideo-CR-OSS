import json
import os
from pathlib import Path
from datetime import datetime, timezone

MEMORY_FILE = Path(__file__).parent.parent / "data" / "workspace_memory.json"


def get_memory(workspace_id: str) -> dict:
    data = _load()
    return data.get(workspace_id, {
        "video_count": 0,
        "horizontal_count": 0,
        "best_hashtags": [],
        "best_duration": 30,
        "best_bgm": "pop",
        "best_tone": "bright",
        "top_performing_videos": [],
        "learned_at": None,
    })


def record_video(workspace_id: str, video_meta: dict):
    data = _load()
    ws = data.get(workspace_id, {
        "video_count": 0, "horizontal_count": 0,
        "best_hashtags": [], "best_duration": 30, "best_bgm": "pop", "best_tone": "bright",
        "top_performing_videos": [], "learned_at": None,
    })

    ws["video_count"] = ws.get("video_count", 0) + 1

    if video_meta.get("mode") == "horizontal":
        ws["horizontal_count"] = ws.get("horizontal_count", 0) + 1

    if video_meta.get("views", 0) > 0:
        perf = {
            "video_path": video_meta.get("path", ""),
            "views": video_meta.get("views", 0),
            "likes": video_meta.get("likes", 0),
            "hashtags": video_meta.get("hashtags", []),
            "duration": video_meta.get("duration", 30),
            "bgm": video_meta.get("bgm", "none"),
            "tone": video_meta.get("tone", "neutral"),
        }
        ws["top_performing_videos"].append(perf)
        ws["top_performing_videos"] = sorted(
            ws["top_performing_videos"], key=lambda v: v["views"], reverse=True
        )[:20]

    data[workspace_id] = ws
    _save(data)


def analyze_and_learn(workspace_id: str) -> dict:
    mem = get_memory(workspace_id)
    top = mem.get("top_performing_videos", [])

    if len(top) < 3:
        return {"learned": False, "reason": "データ不足（最低3本必要）"}

    from collections import Counter
    hashtag_counter = Counter()
    durations = []
    bgms = Counter()
    tones = Counter()

    for v in top[:10]:
        for tag in v.get("hashtags", []):
            hashtag_counter[tag] += v.get("views", 0)
        durations.append(v.get("duration", 30))
        bgms[v.get("bgm", "none")] += v.get("views", 0)
        tones[v.get("tone", "neutral")] += v.get("views", 0)

    learned = {
        "best_hashtags": [t for t, _ in hashtag_counter.most_common(8)],
        "best_duration": int(sum(durations) / len(durations)) if durations else 30,
        "best_bgm": bgms.most_common(1)[0][0] if bgms else "pop",
        "best_tone": tones.most_common(1)[0][0] if tones else "bright",
        "learned_at": datetime.now(timezone.utc).isoformat(),
        "learned": True,
    }

    mem.update(learned)
    data = _load()
    data[workspace_id] = mem
    _save(data)

    return learned


def get_horizontal_count(workspace_id: str) -> int:
    return get_memory(workspace_id).get("horizontal_count", 0)


def _load() -> dict:
    if MEMORY_FILE.exists():
        try:
            with open(MEMORY_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {}


def _save(data: dict):
    MEMORY_FILE.parent.mkdir(parents=True, exist_ok=True)
    with open(MEMORY_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
