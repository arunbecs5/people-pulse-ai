import re
from difflib import SequenceMatcher


def _key(value: str) -> str:
    return re.sub(r"[^a-z0-9+#.]+", " ", value.lower()).strip()


def build_catalogue(rows: list[dict]) -> list[dict]:
    grouped: dict[str, dict] = {}
    for row in rows:
        item = grouped.setdefault(
            str(row["id"]),
            {"id": row["id"], "name": row["name"], "skill_type": row["skill_type"], "aliases": []},
        )
        if row.get("alias"):
            item["aliases"].append(row["alias"])
    return list(grouped.values())


def normalize_skill(name: str, catalogue: list[dict]) -> dict:
    cleaned = name.strip()
    folded = _key(cleaned)
    if not folded:
        return {"original_name": cleaned, "normalized_name": None, "skill_id": None, "skill_type": None, "mapping_status": "unmatched", "confidence": 0}
    for item in catalogue:
        names = [_key(item["name"]), *[_key(alias) for alias in item["aliases"]]]
        if folded in names:
            return {
                "original_name": cleaned,
                "normalized_name": item["name"],
                "skill_id": item["id"],
                "skill_type": item["skill_type"],
                "mapping_status": "matched",
                "confidence": 0.98,
            }
    best = None
    best_score = 0.0
    for item in catalogue:
        for candidate in [item["name"], *item["aliases"]]:
            score = SequenceMatcher(None, folded, _key(candidate)).ratio()
            if score > best_score:
                best = item
                best_score = score
    if best and best_score >= 0.86:
        status = "matched" if best_score >= 0.96 else "partial"
        return {
            "original_name": cleaned,
            "normalized_name": best["name"],
            "skill_id": best["id"],
            "skill_type": best["skill_type"],
            "mapping_status": status,
            "confidence": round(best_score, 3),
        }
    return {
        "original_name": cleaned,
        "normalized_name": cleaned,
        "skill_id": None,
        "skill_type": None,
        "mapping_status": "unmatched",
        "confidence": round(best_score, 3),
    }
