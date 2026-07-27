import re
import json
from pathlib import Path

BANNED_PATTERNS_FILE = Path(__file__).parent.parent / "data" / "banned_patterns.json"

DEFAULT_BANNED = {
    "jp": {
        "words": [
            "殺す", "死ね", "爆破", "自殺", "薬物", "麻薬", "覚醒剤",
            "わいせつ", "ポルノ", "アダルト", "R18", "裏ビデオ",
            "差別", "ヘイト", "誹謗中傷", "脅迫", "ストーカー",
            "個人情報", "クレジットカード", "パスワード",
            "違法", "犯罪", "詐欺", "マルチ商法", "ねずみ講",
        ],
        "patterns": [
            r"(殺|死|爆|自殺|テロ|薬物).*(する|しろ|したい|しよう)",
            r"(わいせつ|ポルノ|アダルト|R18|sex|SEX)",
            r"(差別|ヘイト|誹謗|中傷|脅迫)",
            r"\d{4}[-\s]?\d{4}[-\s]?\d{4}[-\s]?\d{4}",  # Credit card pattern
        ],
        "categories": {
            "violence": ["殺", "死", "爆", "テロ", "自殺", "武器", "暴力"],
            "adult": ["わいせつ", "ポルノ", "アダルト", "R18", "sex", "SEX"],
            "hate": ["差別", "ヘイト", "誹謗", "中傷", "人種", "民族"],
            "illegal": ["違法", "犯罪", "詐欺", "薬物", "麻薬"],
            "privacy": ["個人情報", "パスワード", "クレジットカード", "電話番号", "住所"],
        },
    }
}


def load_banned_patterns() -> dict:
    if BANNED_PATTERNS_FILE.exists():
        try:
            with open(BANNED_PATTERNS_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return DEFAULT_BANNED


def moderate_text(text: str, language: str = "jp") -> dict:
    """Check text for inappropriate or dangerous content."""
    patterns = load_banned_patterns().get(language, DEFAULT_BANNED["jp"])
    flags = []
    violations = []

    # Check banned words
    for word in patterns.get("words", []):
        if word in text:
            violations.append({"type": "banned_word", "match": word})
            flags.append(word)

    # Check regex patterns
    for pattern in patterns.get("patterns", []):
        matches = re.findall(pattern, text, re.IGNORECASE)
        for m in matches:
            violations.append({"type": "banned_pattern", "match": str(m)[:50]})

    # Categorize violations
    categories_found = set()
    for cat, keywords in patterns.get("categories", {}).items():
        for kw in keywords:
            if kw.lower() in text.lower():
                categories_found.add(cat)

    # Check length limits
    if len(text) > 5000:
        flags.append("excessive_length")

    score = 100 - len(violations) * 15 - len(categories_found) * 10
    score = max(0, min(100, score))

    return {
        "safe": len(violations) == 0,
        "score": score,
        "violations": violations,
        "categories": list(categories_found),
        "flags": flags,
        "recommendation": _recommendation(score, categories_found, violations),
    }


def moderate_script(script: dict) -> dict:
    """Check an entire generated script for safety."""
    results = {
        "overall_safe": True,
        "score": 100,
        "checks": {},
    }

    for field in ["title", "narration", "description"]:
        if field in script:
            text = script[field]
            if text:
                check = moderate_text(str(text))
                results["checks"][field] = check
                if not check["safe"]:
                    results["overall_safe"] = False
                results["score"] = min(results["score"], check["score"])

    # Check hashtags
    if "hashtags" in script:
        tags_text = " ".join(str(t) for t in script["hashtags"])
        if tags_text.strip():
            check = moderate_text(tags_text)
            results["checks"]["hashtags"] = check
            if not check["safe"]:
                results["overall_safe"] = False
            results["score"] = min(results["score"], check["score"])

    return results


def moderate_video_content(script_data: dict, command: str, settings: str = "") -> dict:
    """Full content safety review for video generation."""
    all_text = f"{command} {settings} {json.dumps(script_data, ensure_ascii=False)}"

    moderation = moderate_text(all_text)
    script_check = moderate_script(script_data)

    return {
        "overall_safe": moderation["safe"] and script_check["overall_safe"],
        "score": min(moderation["score"], script_check["score"]),
        "text_moderation": moderation,
        "script_moderation": script_check,
        "warnings": _generate_warnings(moderation, script_check),
        "blocked": not moderation["safe"],
    }


def _recommendation(score: int, categories: set, violations: list) -> str:
    if score >= 90:
        return "問題ありません。安全に投稿できます。"
    if score >= 70:
        return "軽微な懸念があります。内容を確認してください。"
    if score >= 50:
        return "いくつかの問題が検出されました。修正を推奨します。"
    return "重大な違反が検出されました。投稿を控えてください。"


def _generate_warnings(moderation: dict, script_check: dict) -> list[str]:
    warnings = []
    for cat in moderation.get("categories", []):
        cat_names = {
            "violence": "暴力的な表現が含まれています",
            "adult": "不適切な成人向け表現が含まれています",
            "hate": "差別的・ヘイト表現が含まれています",
            "illegal": "違法行為を示唆する表現が含まれています",
            "privacy": "個人情報に該当する可能性がある内容が含まれています",
        }
        warnings.append(cat_names.get(cat, f"注意: {cat}"))
    return warnings
