import re

from pydantic import BaseModel, Field

_SKILL_WORDS = (
    "Python", "FastAPI", "Django", "Flask", "PostgreSQL", "MySQL", "MongoDB", "Redis",
    "Kafka", "AWS", "Azure", "GCP", "SQL", "Docker", "Kubernetes", "React", "Node.js",
    "TypeScript", "JavaScript", "Java", "Go", "Spark", "Figma", "Terraform", "GraphQL",
)

_CITIES = (
    "Bengaluru", "Bangalore", "Hyderabad", "Pune", "Chennai", "Mumbai", "Delhi", "New Delhi",
    "Noida", "Gurgaon", "Gurugram", "Kolkata", "Kochi", "Coimbatore", "Ahmedabad", "Jaipur",
    "Indore", "Mysuru", "Mysore", "Trivandrum", "Thiruvananthapuram",
)

_STOP_PLACES = {
    "hybrid", "remote", "onsite", "on-site", "the", "a", "an", "our", "this", "that",
    "please", "now", "here", "there", "office", "city", "location",
}

_INSTRUCTION = re.compile(r"(?is)^help draft a job description[^\n]*\n+")
_LOCATION_CHANGE = re.compile(
    r"(?:change|update|set|move|shift|switch|make)\s+(?:the\s+)?(?:location|base|city|office|workplace)\s+(?:from\s+[A-Za-z .]+?\s+)?(?:to|as|:)\s+(.+)",
    re.I,
)
_LOCATION_IS = re.compile(
    r"(?:location|based|base|city|office)\s*(?:is|should be|will be|to be|to|as|:)\s+(.+)",
    re.I,
)
_MOVE_TO = re.compile(r"\b(?:move to|switch to|use|make it)\s+(.+)", re.I)
_IN_CITY = re.compile(r"\b(?:in|at)\s+([A-Za-z][A-Za-z .]{1,40})")
_TITLE_CHANGE = re.compile(
    r"(?:change|update|set|make)\s+(?:the\s+)?(?:title|role|job title)\s+(?:to|as|:)\s*(.+)",
    re.I,
)
_REVISION = re.compile(
    r"\b(change|update|set|move|switch|instead|make it|now|revise|edit|correct)\b",
    re.I,
)


def _clean_place(raw: str) -> str:
    text = (raw or "").strip(" ,.")
    text = re.split(r"\b(please|thanks|thank you|and then|with|for the|,|\.)", text, maxsplit=1, flags=re.I)[0]
    text = re.sub(r"\b(hybrid|remote|onsite|on-site|on site)\b", "", text, flags=re.I).strip(" ,.")
    if not text or text.lower() in _STOP_PLACES:
        return ""
    for city in _CITIES:
        if re.search(rf"\b{re.escape(city)}\b", text, re.I):
            return city
    if 1 < len(text) < 40 and not re.search(r"\d", text) and len(text.split()) <= 4:
        return text.title() if text.islower() or text.isupper() else text
    return ""


def _parse_turn(text: str) -> dict:
    found: dict = {}
    lower = (text or "").lower()
    if re.search(r"\bintern", lower):
        found["employment_type"] = "intern"
    elif "part time" in lower or "part-time" in lower:
        found["employment_type"] = "part_time"
    elif re.search(r"\bcontract\b", lower):
        found["employment_type"] = "contract"
    elif "full time" in lower or "full-time" in lower or "fulltime" in lower:
        found["employment_type"] = "full_time"
    if "hybrid" in lower:
        found["mode"] = "Hybrid"
    elif re.search(r"\bremote\b", lower):
        found["mode"] = "Remote"
    elif re.search(r"\b(onsite|on-site|on site)\b", lower):
        found["mode"] = "Onsite"
    place = ""
    for pattern in (_LOCATION_CHANGE, _LOCATION_IS, _MOVE_TO):
        match = pattern.search(text)
        if match:
            place = _clean_place(match.group(1))
            if place:
                break
    if not place:
        for match in reversed(list(_IN_CITY.finditer(text))):
            place = _clean_place(match.group(1))
            if place:
                break
    if not place:
        for city in _CITIES:
            if re.search(rf"\b{re.escape(city)}\b", text, re.I) and (
                "location" in lower or _REVISION.search(text) or len(text) < 90
            ):
                place = city
                break
    if place:
        found["place"] = place
    years = re.search(r"(\d+\s*(?:-\s*\d+)?\s*\+?\s*(?:years|yrs))", text, re.I)
    if years:
        found["experience"] = years.group(1).strip()
    skills: list[str] = []
    for skill in _SKILL_WORDS:
        if re.search(rf"\b{re.escape(skill)}\b", text, re.I):
            skills.append(skill)
    listed = re.search(r"skills?\s*[:\-]\s*(.+)", text, re.I)
    if listed:
        skills.extend(item.strip() for item in re.split(r"[,/]", listed.group(1)) if item.strip() and len(item.strip()) < 40)
    if skills:
        found["add_skills"] = skills
    title = ""
    title_change = _TITLE_CHANGE.search(text)
    if title_change:
        title = title_change.group(1).strip()
    elif not _REVISION.search(text):
        headed = re.search(
            r"(?:need|hiring|looking for|draft(?:ing)?(?: a)?|write(?: a)?|generate(?: a)?|jd for)\s+(?:a |an )?(.+?)(?:,|\.| with | for |\n|$)",
            text,
            re.I,
        )
        if headed:
            title = headed.group(1).strip()
        if not title:
            labeled = re.search(r"(?:job title|title|role)\s*[:\-]\s*(.+)", text, re.I)
            if labeled:
                title = labeled.group(1).strip()
        if not title:
            first = text.split(".")[0].split(",")[0].strip()
            first = re.sub(r"^(need|hiring)\s+(?:a |an )?", "", first, flags=re.I)
            if 3 < len(first) < 80:
                title = first
    if title:
        title = re.split(r"\s+in\s+", title, maxsplit=1)[0]
        title = re.sub(r"\b(hybrid|remote|onsite|on-site|internship|intern|contract|full[- ]time)\b", "", title, flags=re.I)
        title = re.sub(r"\s{2,}", " ", title).strip(" -")
        if title:
            found["title"] = title
    for name in ("Engineering", "Design", "Marketing", "Product", "Data", "Human Resources"):
        if name.lower() in lower and "location" not in lower:
            found["department"] = name
            break
    return found


def parse_jd_brief(text: str) -> dict:
    blob = _INSTRUCTION.sub("", text or "").strip()
    turns = [part.strip() for part in re.split(r"\n+", blob) if part.strip()] or ([blob] if blob else [])
    place = ""
    mode = ""
    title = ""
    department = ""
    employment = "full_time"
    experience = ""
    skills: list[str] = []
    for turn in turns:
        part = _parse_turn(turn)
        if part.get("title"):
            title = part["title"]
        if part.get("department"):
            department = part["department"]
        if part.get("place"):
            place = part["place"]
        if part.get("mode"):
            mode = part["mode"]
        if part.get("employment_type"):
            employment = part["employment_type"]
        if part.get("experience"):
            experience = part["experience"]
        skills.extend(part.get("add_skills") or [])
    return {
        "title": title,
        "department": department,
        "location": " / ".join(part for part in (place, mode) if part),
        "employment_type": employment,
        "experience": experience,
        "required_skills": ", ".join(dict.fromkeys(skills)),
        "preferred_skills": "",
        "context": blob[:4000],
    }


class JDSections(BaseModel):
    title: str
    about: str
    responsibilities: list[str] = Field(default_factory=list)
    required_qualifications: list[str] = Field(default_factory=list)
    preferred_qualifications: list[str] = Field(default_factory=list)
    success_criteria: list[str] = Field(default_factory=list)


JD_SECTION_SCHEMA = {
    "type": "object",
    "properties": {
        "title": {"type": "string"},
        "about": {"type": "string"},
        "responsibilities": {"type": "array", "items": {"type": "string"}},
        "required_qualifications": {"type": "array", "items": {"type": "string"}},
        "preferred_qualifications": {"type": "array", "items": {"type": "string"}},
        "success_criteria": {"type": "array", "items": {"type": "string"}},
    },
    "required": [
        "title",
        "about",
        "responsibilities",
        "required_qualifications",
        "preferred_qualifications",
        "success_criteria",
    ],
}

JD_SECTION_SYSTEM = """You write structured job descriptions as JSON only.
Return exactly these keys: title, about, responsibilities, required_qualifications, preferred_qualifications, success_criteria.

Style:
- title: job title only, no markdown.
- about: 2-3 sentences. Mention location and experience when given. No bullets.
- responsibilities: 5-7 short bullets. Start each with a verb.
- required_qualifications: 4-6 short bullets.
- preferred_qualifications: 2-4 short bullets. Empty array if none.
- success_criteria: 2-3 short bullets.
- Each bullet is one line under 140 characters.
- Do not invent compensation, benefits, or company slogans.
- Do not put markdown headings, numbering, or the full JD inside a string.
- Apply the latest conversation follow-up. Keep unchanged sections when a current draft is supplied.
"""

_ITEM_SPLIT = re.compile(r"(?:\n+|;\s+|(?:^|\n)\s*(?:\d+[\.\)]|[-*•])\s+)")
_MARKDOWN_NOISE = re.compile(r"[#>*`]+")
_SECTION_HEADING = re.compile(r"(?im)^#{1,3}\s+(.+)$")
_SECTION_ALIASES = {
    "about the role": "about",
    "about": "about",
    "overview": "about",
    "key responsibilities": "responsibilities",
    "responsibilities": "responsibilities",
    "required qualifications and skills": "required_qualifications",
    "required qualifications": "required_qualifications",
    "required skills": "required_qualifications",
    "qualifications": "required_qualifications",
    "preferred skills": "preferred_qualifications",
    "preferred qualifications": "preferred_qualifications",
    "what success looks like": "success_criteria",
    "success criteria": "success_criteria",
    "success": "success_criteria",
}


def _clean_item(text: str) -> str:
    item = re.sub(r"^\s*(?:\d+[\.\)]|[-*•])\s*", "", (text or "").strip())
    item = re.sub(r"\*\*(.+?)\*\*", r"\1", item)
    item = _MARKDOWN_NOISE.sub("", item)
    item = re.sub(r"\s{2,}", " ", item).strip(" -")
    return item[:240]


def coerce_items(value) -> list[str]:
    if value is None:
        return []
    if isinstance(value, dict):
        return [item for part in value.values() for item in coerce_items(part)]
    if isinstance(value, list):
        return [item for part in value for item in coerce_items(part)]
    text = str(value).strip()
    if not text:
        return []
    if "\n" in text or ";" in text or re.search(r"(?:^|\n)\s*(?:\d+[\.\)]|[-*•])\s+", text):
        return [cleaned for part in _ITEM_SPLIT.split(text) if (cleaned := _clean_item(part))]
    cleaned = _clean_item(text)
    return [cleaned] if cleaned else []


def _plain_about(text: str, fallback: str) -> str:
    cleaned = re.sub(r"(?m)^#{1,3}\s+.*$", " ", text or "")
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    if len(cleaned) < 40:
        return fallback
    return cleaned[:800]


def sections_from_markdown(markdown: str) -> dict:
    found: dict = {"title": "", "about": "", "responsibilities": [], "required_qualifications": [], "preferred_qualifications": [], "success_criteria": []}
    current = "about"
    buffer: list[str] = []
    for raw in (markdown or "").splitlines():
        heading = _SECTION_HEADING.match(raw)
        if heading:
            _flush_section(found, current, buffer)
            buffer = []
            label = heading.group(1).strip().lower()
            if raw.startswith("# ") and not found["title"]:
                found["title"] = _clean_item(heading.group(1))
                current = "about"
                continue
            current = _SECTION_ALIASES.get(label, current)
            continue
        buffer.append(raw)
    _flush_section(found, current, buffer)
    return found


def _flush_section(found: dict, current: str, buffer: list[str]) -> None:
    text = "\n".join(buffer).strip()
    if not text:
        return
    if current == "about":
        found["about"] = (found.get("about") or "") + (" " if found.get("about") else "") + _plain_about(text, text)
        return
    found[current] = list(found.get(current) or []) + coerce_items(text)


def normalize_jd_payload(data: dict | None, brief: dict) -> JDSections:
    fallback = template_jd(brief)
    payload = dict(data or {})
    if isinstance(payload.get("content_md"), str) and payload["content_md"].strip():
        parsed = sections_from_markdown(payload["content_md"])
        for key, value in parsed.items():
            payload.setdefault(key, value)
    about_text = str(payload.get("about") or "")
    if "## " in about_text or about_text.lstrip().startswith("# "):
        parsed = sections_from_markdown(about_text)
        for key, value in parsed.items():
            if value and not payload.get(key):
                payload[key] = value
    title = _clean_item(str(payload.get("title") or brief.get("title") or fallback.title)) or fallback.title
    about = _plain_about(str(payload.get("about") or ""), fallback.about)
    responsibilities = coerce_items(payload.get("responsibilities")) or list(fallback.responsibilities)
    required = coerce_items(payload.get("required_qualifications")) or list(fallback.required_qualifications)
    preferred = coerce_items(payload.get("preferred_qualifications")) or list(fallback.preferred_qualifications)
    success = coerce_items(payload.get("success_criteria")) or list(fallback.success_criteria)
    return JDSections(
        title=title,
        about=about,
        responsibilities=responsibilities[:8],
        required_qualifications=required[:8],
        preferred_qualifications=preferred[:6],
        success_criteria=success[:4],
    )


def template_jd(brief: dict) -> JDSections:
    skills = [item.strip() for item in str(brief.get("required_skills") or "").split(",") if item.strip()]
    preferred = [item.strip() for item in str(brief.get("preferred_skills") or "").split(",") if item.strip()]
    responsibilities = [item.strip() for item in str(brief.get("responsibilities") or "").split("\n") if item.strip()]
    qualifications = [item.strip() for item in str(brief.get("qualifications") or "").split("\n") if item.strip()]
    title = brief.get("title") or "Role"
    about = f"We are hiring a {title} for {brief.get('department') or 'the team'}"
    if brief.get("location"):
        about += f" in {brief['location']}"
    about += "."
    if brief.get("experience"):
        about += f" Typical experience is {brief['experience']}."
    if skills:
        about += f" Core skills include {', '.join(skills[:6])}."
    return JDSections(
        title=title,
        about=about.strip(),
        responsibilities=responsibilities or [
            "Design, build, and maintain reliable solutions for the team.",
            "Work with stakeholders to turn requirements into delivered outcomes.",
            "Improve quality, documentation, and operational reliability.",
        ],
        required_qualifications=qualifications or skills or ["Relevant experience for the stated level."],
        preferred_qualifications=preferred,
        success_criteria=[
            "Deliver maintainable work that matches the agreed outcomes.",
            "Collaborate with the hiring team through the human interview process.",
        ],
    )


def render_jd(sections: JDSections, brief: dict) -> str:
    def bullets(items: list[str]) -> str:
        return "\n".join(f"- {item}" for item in items) if items else "- Not specified"

    return "\n".join(
        [
            f"# {sections.title}",
            "",
            f"**Department:** {brief.get('department') or 'Not specified'}  |  **Experience:** {brief.get('experience') or 'Not specified'}  |  **Employment:** {brief.get('employment_type') or 'Not specified'}",
            f"**Location:** {brief.get('location') or 'Not specified'}",
            "",
            "## About the role",
            sections.about,
            "",
            "## Key responsibilities",
            bullets(sections.responsibilities),
            "",
            "## Required qualifications and skills",
            bullets(sections.required_qualifications),
            "",
            "## Preferred skills",
            bullets(sections.preferred_qualifications),
            "",
            "## What success looks like",
            bullets(sections.success_criteria),
            "",
            "## Hiring process",
            "A recruiter and hiring manager review applications. Interviews are conducted by people using the workflow configured for this requisition.",
        ]
    )


def apply_brief_to_markdown(content_md: str, brief: dict, previous_brief: dict | None = None) -> str:
    updated = content_md or ""
    if not updated.strip():
        return render_jd(template_jd(brief), brief)
    if brief.get("title"):
        updated = re.sub(r"(?m)^# .+", f"# {brief['title']}", updated, count=1)
    updated = re.sub(
        r"\*\*Department:\*\*.*",
        f"**Department:** {brief.get('department') or 'Not specified'}  |  **Experience:** {brief.get('experience') or 'Not specified'}  |  **Employment:** {brief.get('employment_type') or 'Not specified'}",
        updated,
        count=1,
    )
    updated = re.sub(
        r"(\*\*Location:\*\*\s*).*",
        rf"\1{brief.get('location') or 'Not specified'}",
        updated,
        count=1,
    )
    old_loc = str((previous_brief or {}).get("location") or "").strip()
    new_loc = str(brief.get("location") or "").strip()
    if old_loc and new_loc and old_loc != new_loc:
        updated = updated.replace(old_loc, new_loc)
    return updated
