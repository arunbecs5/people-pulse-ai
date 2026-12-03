import io
import re

from peoplepulse_ai.skills import normalize_skill

EMAIL_RE = re.compile(r"[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}", re.I)
PHONE_RE = re.compile(r"(\+?\d[\d\s().-]{8,}\d)")
YEARS_RE = re.compile(r"(\d+(?:\.\d+)?)\+?\s+years?", re.I)
HEADINGS = {
    "experience": ("experience", "work history", "employment history"),
    "education": ("education", "academics"),
    "skills": ("skills", "technical skills", "core competencies"),
    "projects": ("projects", "project experience"),
    "certifications": ("certifications", "certificates", "licenses"),
}


def extract_text(filename: str, data: bytes) -> tuple[str, str]:
    lower = filename.lower()
    if lower.endswith(".pdf"):
        from pypdf import PdfReader

        reader = PdfReader(io.BytesIO(data))
        text = "\n".join(page.extract_text() or "" for page in reader.pages)
        return text, "pdf"
    if lower.endswith(".docx"):
        import docx

        document = docx.Document(io.BytesIO(data))
        return "\n".join(paragraph.text for paragraph in document.paragraphs), "docx"
    if lower.endswith(".txt") or lower.endswith(".md"):
        return data.decode("utf-8", errors="replace"), "text"
    return "", "unsupported"


def ocr_text(data: bytes) -> str | None:
    try:
        import pytesseract
        from PIL import Image
    except ImportError:
        return None
    try:
        return pytesseract.image_to_string(Image.open(io.BytesIO(data)))
    except Exception:
        return None


def _sections(text: str) -> dict[str, str]:
    lines = text.splitlines()
    current = "header"
    buckets = {key: [] for key in ["header", *HEADINGS]}
    for line in lines:
        folded = line.strip().lower().strip(":")
        matched = None
        for name, aliases in HEADINGS.items():
            if folded in aliases:
                matched = name
                break
        if matched:
            current = matched
            continue
        buckets.setdefault(current, []).append(line)
    return {key: "\n".join(value).strip() for key, value in buckets.items()}


def parse_resume(filename: str, data: bytes, catalogue: list[dict]) -> dict:
    text, method = extract_text(filename, data)
    ocr_note = None
    if len(text.strip()) < 40 and filename.lower().endswith((".png", ".jpg", ".jpeg", ".pdf")):
        scanned = ocr_text(data) if not filename.lower().endswith(".pdf") else None
        if scanned:
            text = scanned
            method = "ocr"
        else:
            ocr_note = "OCR is not installed or could not read this file. Text extraction returned little or no text."
    sections = _sections(text)
    email = EMAIL_RE.search(text)
    phone = PHONE_RE.search(text)
    years = YEARS_RE.search(text)
    header_lines = [line.strip() for line in sections.get("header", "").splitlines() if line.strip()]
    name = next((line for line in header_lines if "@" not in line and len(line) < 80 and not PHONE_RE.search(line)), None)
    skill_source = sections.get("skills") or text
    raw_skills = []
    for part in re.split(r"[\n,;/|]", skill_source):
        item = part.strip(" -\t")
        if 1 < len(item) <= 48 and not EMAIL_RE.search(item) and not PHONE_RE.search(item):
            raw_skills.append(item)
    folded_text = text.lower()
    for item in catalogue:
        names = [item["name"], *(item.get("aliases") or [])]
        if any(re.search(r"(?<![a-z0-9])" + re.escape(name) + r"(?![a-z0-9])", folded_text, re.I) for name in names if name and len(name) > 1):
            raw_skills.append(item["name"])
    seen = set()
    skills = []
    for item in raw_skills:
        mapping = normalize_skill(item, catalogue)
        marker = (mapping.get("normalized_name") or mapping["original_name"]).lower()
        if marker in seen:
            continue
        seen.add(marker)
        in_skills_section = item.lower() in (sections.get("skills") or "").lower()
        if mapping["mapping_status"] == "unmatched" and not in_skills_section and len(item.split()) > 4:
            continue
        mapping["evidence"] = item
        mapping["source_section"] = "skills" if in_skills_section else "body"
        skills.append(mapping)
    experience = [{"description": line.strip()} for line in sections.get("experience", "").splitlines() if line.strip()][:12]
    education = [{"qualification": line.strip()} for line in sections.get("education", "").splitlines() if line.strip()][:8]
    certifications = [line.strip() for line in sections.get("certifications", "").splitlines() if line.strip()][:8]
    projects = [{"name": line.strip()} for line in sections.get("projects", "").splitlines() if line.strip()][:8]
    return {
        "full_name": name,
        "email": email.group(0) if email else None,
        "phone": phone.group(0).strip() if phone else None,
        "total_experience_years": float(years.group(1)) if years else None,
        "summary": header_lines[1] if len(header_lines) > 1 else None,
        "skills": skills,
        "experience": experience,
        "education": education,
        "certifications": certifications,
        "projects": projects,
        "domains": [],
        "raw_text": text[:50000],
        "extraction_method": method,
        "ocr_note": ocr_note,
    }
