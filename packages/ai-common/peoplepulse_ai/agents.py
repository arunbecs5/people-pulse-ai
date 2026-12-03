from __future__ import annotations

import re
from typing import Any, Iterable

INTENTS: list[tuple[tuple[str, ...], str]] = [
    (("job description", "write a jd", "draft a jd", "generate a jd", "jd for"), "jd_generation"),
    (("match score", "why is the score", "candidate match", "fit score", "matching score"), "candidate_matching"),
    (("candidate resume", "applicant resume", "parsed resume"), "candidate_resume"),
    (("my resume", "upload resume", "parse my cv"), "employee_resume"),
    (("schedule interview", "schedule an interview", "book an interview", "schedule a round", "set up an interview"), "interview"),
    (("interview question", "scorecard", "missing feedback", "interview panel", "interviews", "interview"), "interview"),
    (("bench", "utilization", "allocate", "available resource", "available python", "developers", "staffing", "backup resource"), "resource"),
    (("skill gap", "learning path", "upskill", "skill coverage"), "skill_mapping"),
    (("apply leave", "apply for leave", "request leave", "book leave"), "leave"),
    (("regularization", "forgot to check", "missed punch", "missed check"), "attendance"),
    (("leave policy", "leave balance", "time off", "vacation", "pto", "leave request"), "leave"),
    (("attendance", "punch", "missing punch", "check-in", "late mark"), "attendance"),
    (("pipeline", "requisition", "open role", "hiring", "candidates", "recruitment"), "recruitment"),
    (("pending approval", "my team", "direct reports", "team inbox"), "manager"),
    (("audit", "who has access", "configuration", "rbac"), "admin"),
    (("policy", "handbook", "what does the", "document"), "knowledge"),
    (("employee directory", "who is", "org chart"), "hr"),
    (("resume", "parsed"), "employee_resume"),
    (("leave",), "leave"),
    (("skill",), "skill_mapping"),
    (("employee",), "hr"),
]

DEFAULT_TOOLS: dict[str, list[str]] = {
    "hr": ["employees.lookup", "leave.policy", "knowledge.search"],
    "manager": ["approvals.inbox", "employees.lookup", "attendance.summary", "skills.gaps"],
    "recruitment": ["recruitment.pipeline", "recruitment.jobs", "recruitment.match"],
    "jd_generation": ["recruitment.draft_jd"],
    "candidate_resume": ["recruitment.match", "recruitment.pipeline"],
    "candidate_matching": ["recruitment.match", "recruitment.jobs"],
    "interview": ["interviews.list", "recruitment.applications", "interviews.panel"],
    "resource": ["resources.search", "resources.utilization"],
    "attendance": ["attendance.anomalies", "attendance.summary"],
    "leave": ["leave.balances", "leave.policy"],
    "skill_mapping": ["skills.gaps", "skills.profile"],
    "employee_resume": ["skills.profile"],
    "knowledge": ["knowledge.search"],
    "admin": ["audit.recent", "knowledge.search"],
}

GUARDRAILS: dict[str, str] = {
    "recruitment": "Match scores are explanations, not hiring decisions. I cannot reject a candidate or publish a job.",
    "candidate_matching": "The stored score is evidence for a recruiter. It is not a hiring decision.",
    "candidate_resume": "Unconfirmed extraction is not verified skill data.",
    "jd_generation": "A generated description is a draft until HR approves it. I will not publish the requisition from chat.",
    "interview": "PeoplePulse does not conduct interviews. Scheduling is a confirmation plan for a recruiter. These notes are for the human panel.",
    "resource": "Allocation stays proposed until a resource manager confirms it on the resource screen.",
    "leave": "I will not file a leave request from chat. Use the leave screen to submit dates.",
    "attendance": "I cannot approve attendance exceptions.",
    "skill_mapping": "Manager-validated proficiency wins over self-assessment. AI-detected years are not proficiency.",
    "employee_resume": "Suggestions do not overwrite manager-validated skills.",
    "hr": "I will not change employment status from chat.",
    "manager": "Approvals still need a human decision on the domain screen.",
    "admin": "I can explain configuration. I will not change roles or permissions.",
    "knowledge": "Answers come only from documents you can access.",
}

SKILL_HINTS = (
    "python", "java", "react", "fastapi", "django", "aws", "azure", "sql", "postgresql",
    "kubernetes", "docker", "golang", "go", "node", "typescript", "javascript",
)


def classify(message: str) -> str:
    text = (message or "").lower()
    for words, code in INTENTS:
        if any(word in text for word in words):
            return code
    return "knowledge"


def resolve_agent_code(message: str, agent_code: str | None) -> tuple[str, bool]:
    raw = (agent_code or "").strip()
    if raw and raw.lower() != "auto":
        return raw, False
    return classify(message), True


def extract_skill(message: str) -> str:
    text = (message or "").lower()
    for skill in SKILL_HINTS:
        if re.search(rf"\b{re.escape(skill)}\b", text):
            return skill
    return ""


def select_tools(code: str, message: str, allowlist: Iterable[str] | None, registered: Iterable[str]) -> list[str]:
    allow = list(allowlist or [])
    known = set(registered)
    wanted = list(DEFAULT_TOOLS.get(code, []))
    text = (message or "").lower()
    extras = []
    if any(word in text for word in ("policy", "handbook", "what does")) and "knowledge.search" in allow:
        extras.append("knowledge.search")
    if any(word in text for word in ("approval", "inbox", "waiting")) and "approvals.inbox" in allow:
        extras.append("approvals.inbox")
    if any(word in text for word in ("gap", "skill")) and "skills.gaps" in allow:
        extras.append("skills.gaps")
    if extract_skill(message) and "resources.search" in allow:
        extras.append("resources.search")
    if any(word in text for word in ("question", "scorecard")) and "interviews.suggest_questions" in allow:
        extras.append("interviews.suggest_questions")
    if any(word in text for word in ("schedule", "book an interview", "book a round")):
        if "recruitment.applications" in allow:
            extras.append("recruitment.applications")
        if "interviews.panel" in allow:
            extras.append("interviews.panel")
    ordered: list[str] = []
    for name in wanted + extras:
        if name in allow and name in known and name not in ordered:
            ordered.append(name)
    if not ordered:
        ordered = [name for name in allow if name in known][:3]
    return ordered[:4]


def as_rows(payload: Any) -> list[dict]:
    if payload is None:
        return []
    if isinstance(payload, list):
        return [item for item in payload if isinstance(item, dict)]
    if isinstance(payload, dict):
        if payload.get("message") and not any(key in payload for key in ("items", "matches", "citations", "answer")):
            return []
        for key in ("items", "matches", "data", "results", "coverage"):
            value = payload.get(key)
            if isinstance(value, list):
                return [item for item in value if isinstance(item, dict)]
        return [payload]
    return []


def display_name(row: dict | None) -> str:
    if not row:
        return "Unknown"
    if row.get("full_name"):
        return str(row["full_name"])
    first, last = row.get("first_name"), row.get("last_name")
    if first or last:
        return f"{first or ''} {last or ''}".strip()
    return str(row.get("name") or row.get("title") or row.get("email") or "Unknown")


def _join(parts: Iterable[str], limit: int = 8) -> str:
    items = [part for part in parts if part]
    extra = f", and {len(items) - limit} more" if len(items) > limit else ""
    return "; ".join(items[:limit]) + extra


def format_tool_output(name: str, output: Any) -> str:
    if isinstance(output, dict) and output.get("message") and not as_rows(output) and "answer" not in output:
        return f"{name.replace('.', ' ')} could not run: {output['message']}"
    rows = as_rows(output)
    if name == "knowledge.search" and isinstance(output, dict):
        answer = str(output.get("answer") or "").strip()
        citations = output.get("citations") or []
        titles = [str(item.get("title")) for item in citations if isinstance(item, dict) and item.get("title")]
        if answer.startswith("Retrieved passages:") and citations:
            snippets = []
            for item in citations[:3]:
                title = item.get("title") or "a document"
                excerpt = " ".join(str(item.get("excerpt") or "").split())[:220]
                snippets.append(f"According to {title}, {excerpt}" if excerpt else f"I found {title}.")
            answer = " ".join(snippets) or answer
        if titles:
            answer = (answer + f" Sources: {', '.join(titles[:4])}.").strip()
        return answer or "No accessible document contained a match for that question."
    if name in {"employees.lookup", "interviews.panel"}:
        if not rows:
            return "No employee records were returned for your scope."
        people = [f"{display_name(row)} ({row.get('designation') or row.get('department') or row.get('work_email') or row.get('employee_code') or 'employee'})" for row in rows]
        return f"There are {len(rows)} people in your scope: {_join(people)}."
    if name == "attendance.summary" or name == "attendance.anomalies":
        if not rows:
            return "There are no attendance exceptions in your scope right now."
        labels = [f"{display_name(row)} {row.get('status') or 'exception'} on {str(row.get('work_date') or '')[:10]}" for row in rows]
        return f"I found {len(rows)} attendance exceptions: {_join(labels)}."
    if name == "leave.balances":
        if not rows:
            return "No leave balances were returned."
        lines = [f"{row.get('name') or 'Leave'}: {row.get('allocated')} allocated, {row.get('used')} used, {row.get('pending')} pending" for row in rows]
        return "Leave balances: " + _join(lines, 6) + "."
    if name == "leave.policy":
        if not rows:
            return "No leave types are configured."
        names = [str(row.get("name") or row.get("code")) for row in rows]
        return f"Configured leave types: {', '.join(names)}."
    if name == "recruitment.draft_jd":
        data = output if isinstance(output, dict) else {}
        brief = data.get("brief") if isinstance(data.get("brief"), dict) else {}
        title = str(brief.get("title") or "").strip()
        location = str(brief.get("location") or "").strip()
        source = str(data.get("source") or "")
        if data.get("content_md") and title:
            location_text = f" Location is now {location}." if location else ""
            if source in {"mock", "template"}:
                origin = " I rebuilt the preview from the conversation; a live model is not connected."
            else:
                origin = " The model rewrote the draft from your latest prompt."
            return f"I updated the draft for {title}.{location_text}{origin} Review it on the right. It is unpublished."
        missing = data.get("missing") or (["a job title"] if not title else [])
        if missing:
            return "I can draft from conversation. Please include " + ", ".join(str(item) for item in missing) + "."
        return "I drafted a preview from the prompt. It stays unpublished until a recruiter saves and HR approves it."
    if name == "recruitment.jobs":
        if not rows:
            return "There are no requisitions in your scope."
        jobs = [f"{row.get('title') or 'Role'} ({row.get('status') or row.get('publication_status') or 'open'}, {row.get('openings') or 0} openings)" for row in rows]
        return f"There are {len(rows)} requisitions: {_join(jobs)}."
    if name == "recruitment.pipeline":
        if not rows:
            return "The hiring pipeline has no staged applications yet."
        stages = [f"{row.get('stage') or 'stage'}: {row.get('total') or 0}" for row in rows]
        return "Pipeline by stage: " + _join(stages, 10) + "."
    if name in {"recruitment.match", "recruitment.applications"}:
        if not rows:
            return "No applications were returned."
        apps = []
        for row in rows:
            score = row.get("latest_score")
            score_text = f", match {score}" if score not in (None, "") else ""
            apps.append(f"{display_name(row)} for {row.get('title') or 'a role'} at {row.get('stage') or 'unknown stage'}{score_text}")
        return f"Applications: {_join(apps)}. Those scores are not hiring decisions."
    if name == "interviews.list":
        if not rows:
            return "No interviews are visible to you."
        items = [f"{row.get('candidate_name') or 'candidate'} for {row.get('job_title') or 'a role'} ({row.get('status') or 'scheduled'})" for row in rows]
        return f"Interviews: {_join(items)}."
    if name == "interviews.suggest_questions":
        questions = (output or {}).get("questions") if isinstance(output, dict) else None
        if not questions:
            return "No interview question templates were generated."
        return "Starter questions for a human interviewer: " + " ".join(f"{index}. {item}" for index, item in enumerate(questions[:6], start=1))
    if name == "resources.search":
        note = output.get("note") if isinstance(output, dict) else None
        people_rows = as_rows(output.get("available") if isinstance(output, dict) and output.get("available") is not None else output)
        if not people_rows:
            return note or "No people currently meet the availability filter."
        people = []
        for row in people_rows:
            allocated = row.get("allocated_pct")
            available = 100 - float(allocated or 0)
            skills = row.get("skills") or []
            skill_text = ", ".join(str(item) for item in skills[:4]) if isinstance(skills, list) else str(skills)
            people.append(f"{display_name(row)} (~{int(available)}% free{', ' + skill_text if skill_text else ''})")
        listing = f"Available people: {_join(people)}."
        return f"{note} {listing}".strip() if note else listing
    if name == "resources.utilization":
        data = output if isinstance(output, dict) else {}
        if not data:
            return "Utilization summary is unavailable."
        return (
            f"Workforce snapshot: {data.get('people') or 0} people, {data.get('bench') or 0} on bench, "
            f"average allocated {data.get('average_allocated') or 0}%, average billable {data.get('average_billable') or 0}%."
        )
    if name == "skills.profile":
        if not rows:
            return "No skill profile rows were returned."
        skills = [f"{row.get('name') or row.get('skill') or 'skill'} ({row.get('validation_status') or row.get('manager_proficiency') or row.get('self_proficiency') or 'listed'})" for row in rows]
        return f"Skill records: {_join(skills)}."
    if name == "skills.gaps":
        data = output if isinstance(output, dict) else {}
        risks = data.get("team_risks") or []
        coverage = data.get("coverage") or []
        if risks:
            lines = [f"{item.get('skill')}: {item.get('risk')} ({item.get('holders')} people)" for item in risks[:6]]
            return "Skill-gap risks: " + _join(lines, 6) + "."
        thin = [f"{item.get('name')} held by {item.get('people') or 0}" for item in coverage[:6]]
        return ("Catalogue coverage is thinnest for: " + _join(thin, 6) + ".") if thin else "No skill-gap matrix is available yet."
    if name == "audit.recent":
        if not rows:
            return "No recent audit events are visible."
        events = [f"{row.get('action') or 'event'} on {row.get('entity_type') or 'record'}" for row in rows]
        return f"Recent audit events: {_join(events)}."
    if name == "approvals.inbox":
        if not rows:
            return "There are no pending approvals in your inbox."
        items = [f"{row.get('module') or 'item'} {row.get('entity_type') or ''} ({row.get('status') or 'pending'})" for row in rows]
        return f"Pending approvals: {_join(items)}."
    if not rows:
        return f"{name.replace('.', ' ')} returned no records."
    return f"{name.replace('.', ' ')} returned {len(rows)} records."


REPLY_MARKDOWN_STYLE = """Write the operator-facing reply in markdown using this exact outline:

## Answer
One or two sentences.

## Details
- Short bullets taken only from the supplied facts
- One fact per bullet, one line each

## Note
One sentence about what you will not do (publish, hire, allocate, or change records).

Do not dump JSON, Python objects, or API payloads. Do not invent people, dates, or scores. Do not use tables.
"""


def normalize_llm_reply(text: str, fallback: str) -> str:
    cleaned = (text or "").strip()
    cleaned = re.sub(r"^```(?:markdown|md)?\s*", "", cleaned, flags=re.I)
    cleaned = re.sub(r"\s*```$", "", cleaned).strip()
    if not cleaned or cleaned.startswith("[LABELED TEMPLATE") or cleaned[:1] in "{[":
        return fallback
    if len(cleaned) < 20:
        return fallback
    return cleaned[:4000]


def skip_llm_narration(agent_code: str, tool_names: Iterable[str] | None = None) -> bool:
    """Avoid a second model call when a tool already used the LLM or wrote the operator reply."""
    names = set(tool_names or [])
    if agent_code == "jd_generation" or "recruitment.draft_jd" in names:
        return True
    if "knowledge.search" in names:
        return True
    return False


def compose_reply_text(agent: dict, message: str, facts: list[str]) -> str:
    name = agent.get("name") or "The agent"
    code = str(agent.get("code") or "")
    failed = [fact.strip() for fact in facts if fact and "could not run" in fact]
    usable = [
        fact.strip()
        for fact in facts
        if fact and "could not run" not in fact and not fact.startswith("No accessible document")
    ]
    if not usable:
        usable = [fact.strip() for fact in facts if fact and "could not run" not in fact]
    intro = f"{name} reviewed the live records for your question."
    if "pipeline" in (message or "").lower() and code == "recruitment":
        intro = "Here is the live recruitment snapshot."
    elif code == "leave":
        intro = "Here is what I can see about leave."
    elif code == "resource":
        intro = "Here is who looks available from current allocations."
    elif code == "knowledge":
        intro = "Here is what the documents you can access say."
    elif code == "manager":
        intro = "Here is the team view from your scope."
    elif code == "jd_generation":
        intro = "I applied your latest prompt to the job description."
    if not usable:
        details = ["I could not load live records for this question with the tools available to this agent."]
        if failed:
            details.append(failed[0])
    else:
        details = usable
    guard = GUARDRAILS.get(code, "Writes stay on the domain screens.")
    bullets = "\n".join(f"- {item}" for item in details)
    return f"## Answer\n{intro}\n\n## Details\n{bullets}\n\n## Note\n{guard}".strip()
