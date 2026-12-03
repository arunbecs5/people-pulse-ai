import re
from datetime import datetime, timezone

DATE_RE = re.compile(r"\b(?:\d{1,2}[/-]\d{1,2}[/-]\d{2,4}|\d{4}-\d{2}-\d{2}|(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]* \d{1,2},? \d{4})\b", re.I)
ACTION_RE = re.compile(r"\b(must|should|action|todo|follow up|deadline|please)\b", re.I)
RISK_RE = re.compile(r"\b(risk|issue|blocker|delay|compliance|penalty)\b", re.I)


def _sentences(text: str) -> list[str]:
    cleaned = " ".join((text or "").split())
    if not cleaned:
        return []
    parts = re.split(r"(?<=[.!?])\s+", cleaned)
    return [part.strip() for part in parts if part.strip()]


def extractive_summary(text: str) -> dict:
    sentences = _sentences(text)
    if not sentences:
        absent = "No extractable text was found in this document."
        return {
            "short": absent,
            "detailed": absent,
            "executive": absent,
            "sections": [],
            "key_points": [],
            "dates": [],
            "action_items": [],
            "risks": [],
            "entities": [],
            "found": False,
            "source": "extractive",
        }
    short = " ".join(sentences[:2])[:500]
    detailed = " ".join(sentences[:8])[:2500]
    executive = sentences[0][:400]
    key_points = sentences[:5]
    dates = DATE_RE.findall(text or "")[:12]
    action_items = [sentence for sentence in sentences if ACTION_RE.search(sentence)][:8]
    risks = [sentence for sentence in sentences if RISK_RE.search(sentence)][:8]
    entities = sorted({match.group(0) for match in re.finditer(r"\b[A-Z][a-z]+(?:\s+[A-Z][a-z]+)+\b", text or "")})[:20]
    return {
        "short": short,
        "detailed": detailed,
        "executive": executive,
        "sections": [{"heading": f"Section {index + 1}", "text": sentence} for index, sentence in enumerate(sentences[:6])],
        "key_points": key_points,
        "dates": dates,
        "action_items": action_items,
        "risks": risks,
        "entities": entities,
        "found": True,
        "source": "extractive",
        "generated_at": datetime.now(timezone.utc).isoformat(),
    }


def labeled_mock_summary(text: str) -> dict:
    payload = extractive_summary(text)
    payload["source"] = "mock"
    payload["short"] = "[LABELED TEMPLATE — LLM_PROVIDER=mock] " + payload["short"]
    payload["detailed"] = "[LABELED TEMPLATE — LLM_PROVIDER=mock. This is extractive text, not a model completion.] " + payload["detailed"]
    payload["executive"] = "[LABELED TEMPLATE — LLM_PROVIDER=mock] " + payload["executive"]
    return payload
