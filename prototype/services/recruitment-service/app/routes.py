from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, Request, UploadFile
from pydantic import BaseModel, Field

from peoplepulse_ai.jd import JDSections, apply_brief_to_markdown, parse_jd_brief, render_jd, template_jd
from peoplepulse_ai.provider import complete_json
from peoplepulse_ai.resume_jobs import persist_parsed_resume
from peoplepulse_ai.scoring import compute_match
from peoplepulse_auth.principal import Principal
from peoplepulse_authz.deps import require
from peoplepulse_authz.scope import Args
from peoplepulse_common.audit import write_audit
from peoplepulse_common.db import connection, trace_id
from peoplepulse_common.errors import AppError, bad_request, conflict, forbidden, not_found
from peoplepulse_common.files import save_upload, stored_file_response
from peoplepulse_common.paging import PageParams, page_payload
from peoplepulse_common.serializers import dump
from peoplepulse_common.workflow import decide_approval, open_approval
from peoplepulse_messaging.outbox import notify

router = APIRouter()


def _parse_optional_uuid(value: str | None) -> UUID | None:
    if not value:
        return None
    return UUID(value)


class JobBody(BaseModel):
    title: str
    department_id: UUID | None = None
    hiring_manager_id: UUID | None = None
    recruiter_id: UUID | None = None
    employment_type: str = "full_time"
    location_id: UUID | None = None
    location_text: str | None = None
    experience_min: float | None = None
    experience_max: float | None = None
    openings: int = 1
    priority: str = "normal"
    workflow_id: UUID | None = None
    responsibilities: str | None = None
    qualifications: str | None = None
    required_skills: list[str] = Field(default_factory=list)
    preferred_skills: list[str] = Field(default_factory=list)
    compensation_min: float | None = None
    compensation_max: float | None = None
    match_weights: dict | None = None


class JDBrief(BaseModel):
    title: str | None = None
    department: str | None = None
    experience: str | None = None
    employment_type: str | None = None
    location: str | None = None
    required_skills: str | None = None
    preferred_skills: str | None = None
    responsibilities: str | None = None
    qualifications: str | None = None
    context: str | None = None
    current_content_md: str | None = None


class JDEdit(BaseModel):
    content_md: str


class CandidateBody(BaseModel):
    full_name: str
    email: str | None = None
    phone: str | None = None
    source: str | None = None
    total_experience: float | None = None
    job_id: UUID | None = None


class ConfirmSkill(BaseModel):
    extracted_skill_id: UUID
    action: str
    skill_id: UUID | None = None


class ConfirmBody(BaseModel):
    skills: list[ConfirmSkill] = Field(default_factory=list)
    apply_contact: bool = True
    full_name: str | None = None
    email: str | None = None
    phone: str | None = None
    total_experience: float | None = None


class DecisionBody(BaseModel):
    decision: str
    notes: str | None = None


APPLICATION_STAGES = ("applied", "screening", "shortlisted", "interview", "selected", "rejected", "hold", "withdrawn")


class StageBody(BaseModel):
    stage: str
    notes: str | None = None


class ApplyBody(BaseModel):
    job_id: UUID


class NoteBody(BaseModel):
    body: str


def _status_for_stage(stage: str) -> str:
    if stage == "rejected":
        return "rejected"
    if stage == "withdrawn":
        return "withdrawn"
    if stage == "selected":
        return "open"
    return "open"


def _job_filter(principal: Principal, args: Args, alias: str = "j") -> str:
    if "super_admin" in principal.roles or (principal.scope_type == "organization" and principal.has("recruitment.job.read")):
        return "TRUE"
    parts = [f"{alias}.created_by = {args.add(principal.user_id)}"]
    if principal.employee_id:
        parts.append(f"{alias}.recruiter_id = {args.add(principal.employee_id)}")
        parts.append(f"{alias}.hiring_manager_id = {args.add(principal.employee_id)}")
    return "(" + " OR ".join(parts) + ")"


def _public_job(row, principal: Principal) -> dict:
    item = dump(row)
    if not principal.has("recruitment.compensation.read"):
        item.pop("compensation_min", None)
        item.pop("compensation_max", None)
    return item


async def _assert_job(conn, principal: Principal, job_id: UUID):
    args = Args()
    clause = _job_filter(principal, args, "j")
    row = await conn.fetchrow(f"SELECT * FROM recruitment.job_requisitions j WHERE j.id = {args.add(job_id)} AND {clause}", *args.values)
    if row is None:
        raise not_found("Job not found")
    return row


@router.get("/api/v1/jobs/stats")
async def job_stats(conn=Depends(connection), principal: Principal = Depends(require("recruitment.job.read"))):
    args = Args()
    clause = _job_filter(principal, args, "j")
    row = await conn.fetchrow(
        f"""
        SELECT count(*) AS total,
               count(*) FILTER (WHERE status = 'draft') AS drafts,
               count(*) FILTER (WHERE publication_status = 'published') AS published
        FROM recruitment.job_requisitions j WHERE {clause}
        """,
        *args.values,
    )
    return dump(row)


@router.get("/api/v1/jobs")
async def list_jobs(page: int = 1, page_size: int = 20, q: str | None = None, conn=Depends(connection), principal: Principal = Depends(require("recruitment.job.read"))):
    params = PageParams(page=page, page_size=page_size)
    args = Args()
    filters = [_job_filter(principal, args, "j")]
    if q:
        filters.append(f"lower(j.title) LIKE {args.add('%' + q.lower() + '%')}")
    where = " AND ".join(filters)
    total = await conn.fetchval(f"SELECT count(*) FROM recruitment.job_requisitions j WHERE {where}", *args.values)
    rows = await conn.fetch(
        f"""
        SELECT j.*, d.name AS department,
               COALESCE(stats.applicant_count, 0) AS applicant_count,
               COALESCE(stats.pipeline_count, 0) AS pipeline_count,
               COALESCE(stats.hired_count, 0) AS hired_count,
               COALESCE(stats.selected_count, 0) AS selected_count,
               COALESCE(stats.rejected_count, 0) AS rejected_count
        FROM recruitment.job_requisitions j
        LEFT JOIN public.departments d ON d.id = j.department_id
        LEFT JOIN LATERAL (
            SELECT count(*) AS applicant_count,
                   count(*) FILTER (
                     WHERE x.stage IN ('applied', 'screening', 'shortlisted', 'interview')
                       AND COALESCE(x.status, 'open') NOT IN ('rejected', 'hired', 'withdrawn')
                   ) AS pipeline_count,
                   count(*) FILTER (WHERE x.stage IN ('selected', 'hired') OR x.status IN ('hired', 'selected')) AS hired_count,
                   count(*) FILTER (WHERE x.stage = 'selected' OR x.status = 'hired') AS selected_count,
                   count(*) FILTER (WHERE x.status = 'rejected' OR x.stage = 'rejected') AS rejected_count
            FROM recruitment.candidate_applications x
            WHERE x.job_id = j.id
        ) stats ON true
        WHERE {where}
        ORDER BY j.created_at DESC
        LIMIT {args.add(params.page_size)} OFFSET {args.add(params.offset)}
        """,
        *args.values,
    )
    return page_payload([_public_job(row, principal) for row in rows], total, params)


@router.post("/api/v1/jobs", status_code=201)
async def create_job(body: JobBody, request: Request, conn=Depends(connection), principal: Principal = Depends(require("recruitment.job.create"))):
    from peoplepulse_ai.scoring import DEFAULT_WEIGHTS, normalize_weights

    try:
        weights = normalize_weights(body.match_weights) if body.match_weights else dict(DEFAULT_WEIGHTS)
    except ValueError as exc:
        raise bad_request(str(exc)) from exc
    async with conn.transaction():
        row = await conn.fetchrow(
            """
            INSERT INTO recruitment.job_requisitions
            (code, title, department_id, hiring_manager_id, recruiter_id, employment_type, location_id, location_text,
             experience_min, experience_max, openings, priority, workflow_id, responsibilities, qualifications,
             compensation_min, compensation_max, match_weights, created_by)
            VALUES ('JOB-' || nextval('recruitment.job_code_seq'), $1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12,$13,$14,$15,$16,$17,$18)
            RETURNING *
            """,
            body.title,
            body.department_id,
            body.hiring_manager_id,
            body.recruiter_id or principal.employee_id,
            body.employment_type,
            body.location_id,
            body.location_text,
            body.experience_min,
            body.experience_max,
            body.openings,
            body.priority,
            body.workflow_id,
            body.responsibilities,
            body.qualifications,
            body.compensation_min if principal.has("recruitment.compensation.read") else None,
            body.compensation_max if principal.has("recruitment.compensation.read") else None,
            weights,
            principal.user_id,
        )
        description_id = await conn.fetchval("INSERT INTO recruitment.job_descriptions (job_id) VALUES ($1) RETURNING id", row["id"])
        for name in body.required_skills:
            await conn.execute("INSERT INTO recruitment.job_skills (job_id, skill_name, requirement) VALUES ($1,$2,'required')", row["id"], name)
        for name in body.preferred_skills:
            await conn.execute("INSERT INTO recruitment.job_skills (job_id, skill_name, requirement) VALUES ($1,$2,'preferred')", row["id"], name)
        await write_audit(conn, principal, "job.created", "job_requisition", row["id"], after={"code": row["code"], "title": row["title"]}, trace_id=trace_id(request))
    created = dict(row)
    created["job_description_id"] = description_id
    return _public_job(created, principal)


@router.get("/api/v1/jobs/{job_id}")
async def get_job(job_id: UUID, conn=Depends(connection), principal: Principal = Depends(require("recruitment.job.read"))):
    row = await _assert_job(conn, principal, job_id)
    item = _public_job(row, principal)
    item["skills"] = [dump(skill) for skill in await conn.fetch("SELECT * FROM recruitment.job_skills WHERE job_id = $1", job_id)]
    item["description"] = dump(await conn.fetchrow("SELECT * FROM recruitment.job_descriptions WHERE job_id = $1", job_id))
    if item["description"]:
        item["versions"] = [
            dump(version)
            for version in await conn.fetch(
                "SELECT id, version_no, source, model_provider, model_name, prompt_version, created_at, content_md FROM recruitment.job_description_versions WHERE job_description_id = $1 ORDER BY version_no DESC",
                item["description"]["id"],
            )
        ]
        if item["description"].get("current_version_id"):
            current = next((version for version in item["versions"] if version["id"] == item["description"]["current_version_id"]), item["versions"][0] if item["versions"] else None)
            item["content_md"] = current["content_md"] if current else None
    item["applications"] = [
        dump(app)
        for app in await conn.fetch(
            """
            SELECT a.id, a.candidate_id, a.stage, a.status, a.applied_at, c.full_name, c.email, c.total_experience,
                   s.overall AS latest_score, s.explanation
            FROM recruitment.candidate_applications a
            JOIN recruitment.candidates c ON c.id = a.candidate_id
            LEFT JOIN LATERAL (
                SELECT overall, explanation FROM recruitment.candidate_job_match_scores
                WHERE application_id = a.id ORDER BY created_at DESC LIMIT 1
            ) s ON true
            WHERE a.job_id = $1
            ORDER BY a.applied_at DESC
            """,
            job_id,
        )
    ]
    item["pipeline"] = [dump(row) for row in await conn.fetch("SELECT stage, count(*) AS total FROM recruitment.candidate_applications WHERE job_id = $1 GROUP BY stage ORDER BY stage", job_id)]
    item["approvals"] = [
        dump(row)
        for row in await conn.fetch(
            "SELECT id, status, current_step, created_at FROM public.approval_requests WHERE entity_type = 'job_requisition' AND entity_id = $1 ORDER BY created_at DESC",
            job_id,
        )
    ]
    return item


async def _draft(settings, brief: dict, current_content_md: str | None = None):
    if getattr(settings, "llm_provider", "mock") == "mock":
        sections = template_jd(brief)
        return sections, {"provider": "mock", "model": "template", "source": "mock", "usage": None}
    try:
        data, usage = await complete_json(
            settings,
            system="You write and revise job descriptions. Apply the latest conversation follow-up to the brief. Return JSON with keys title, about, responsibilities, required_qualifications, preferred_qualifications, success_criteria. List values are arrays of strings. Do not invent compensation. Keep unchanged sections when a current draft is supplied.",
            user="Brief:\n"
            + str({key: value for key, value in brief.items() if key != "context"})
            + "\n\nConversation:\n"
            + str(brief.get("context") or "")
            + ("\n\nCurrent draft to revise:\n" + current_content_md if current_content_md else ""),
        )
        return JDSections.model_validate(data), {"provider": "ollama", "model": getattr(settings, "ollama_model", "ollama"), "source": "ai", "usage": usage}
    except (AppError, ValueError, TypeError):
        sections = template_jd(brief)
        return sections, {"provider": "template", "model": "template", "source": "template", "usage": None}


def _brief_from(body: JDBrief) -> dict:
    parsed = parse_jd_brief(body.context or "")
    return {
        "title": (body.title or parsed["title"] or "").strip(),
        "department": (body.department or parsed["department"] or "").strip(),
        "experience": (body.experience or parsed["experience"] or "").strip(),
        "employment_type": body.employment_type or parsed["employment_type"] or "full_time",
        "location": (body.location or parsed["location"] or "").strip(),
        "required_skills": (body.required_skills or parsed["required_skills"] or "").strip(),
        "preferred_skills": (body.preferred_skills or parsed["preferred_skills"] or "").strip(),
        "responsibilities": body.responsibilities or "",
        "qualifications": body.qualifications or "",
        "context": (body.context or parsed["context"] or "").strip(),
    }


@router.post("/api/v1/jobs/descriptions/preview")
async def preview_jd(body: JDBrief, request: Request, principal: Principal = Depends(require("recruitment.job.read", "recruitment.job.create", "recruitment.job.update"))):
    previous = parse_jd_brief("\n".join((body.context or "").strip().split("\n")[:-1])) if (body.context or "").count("\n") else {}
    brief = _brief_from(body)
    missing = []
    if not brief["title"]:
        missing.append("a job title")
    if missing:
        return {"content_md": None, "brief": brief, "missing": missing, "published": False, "source": "conversation", "provider": "none"}
    sections, meta = await _draft(request.app.state.settings, brief, body.current_content_md)
    content = render_jd(sections, brief)
    if body.current_content_md and meta["source"] in {"mock", "template"}:
        content = apply_brief_to_markdown(body.current_content_md, brief, previous)
    return {
        "content_md": content,
        "sections": sections.model_dump(),
        "brief": brief,
        "source": meta["source"],
        "provider": meta["provider"],
        "model": meta["model"],
        "published": False,
        "token_usage": meta["usage"],
    }


@router.post("/api/v1/jobs/{job_id}/descriptions/generate")
async def generate_jd(job_id: UUID, body: JDBrief, request: Request, conn=Depends(connection), principal: Principal = Depends(require("recruitment.job.update"))):
    job = await _assert_job(conn, principal, job_id)
    department = body.department
    if not department and job["department_id"]:
        department = await conn.fetchval("SELECT name FROM public.departments WHERE id = $1", job["department_id"])
    skills = await conn.fetch("SELECT skill_name, requirement FROM recruitment.job_skills WHERE job_id = $1", job_id)
    brief = {
        "title": body.title or job["title"],
        "department": department,
        "experience": body.experience or f"{job['experience_min'] or ''} - {job['experience_max'] or ''}".strip(" -"),
        "employment_type": body.employment_type or job["employment_type"],
        "location": body.location or job["location_text"],
        "required_skills": body.required_skills or ", ".join(skill["skill_name"] for skill in skills if skill["requirement"] == "required"),
        "preferred_skills": body.preferred_skills or ", ".join(skill["skill_name"] for skill in skills if skill["requirement"] == "preferred"),
        "responsibilities": body.responsibilities or job["responsibilities"],
        "qualifications": body.qualifications or job["qualifications"],
        "context": body.context,
    }
    sections, meta = await _draft(request.app.state.settings, brief)
    content = render_jd(sections, brief)
    description = await conn.fetchrow("SELECT * FROM recruitment.job_descriptions WHERE job_id = $1", job_id)
    version_no = await conn.fetchval("SELECT COALESCE(MAX(version_no), 0) + 1 FROM recruitment.job_description_versions WHERE job_description_id = $1", description["id"])
    version = await conn.fetchrow(
        """
        INSERT INTO recruitment.job_description_versions
        (job_description_id, version_no, content_md, sections, source, model_provider, model_name, prompt_version, created_by)
        VALUES ($1,$2,$3,$4,$5,$6,$7,'jd-v1',$8) RETURNING *
        """,
        description["id"],
        version_no,
        content,
        sections.model_dump(),
        meta["source"],
        meta["provider"],
        meta["model"],
        principal.user_id,
    )
    await conn.execute("UPDATE recruitment.job_descriptions SET current_version_id = $2, status = 'draft' WHERE id = $1", description["id"], version["id"])
    await write_audit(conn, principal, "job_description.drafted", "job_description", description["id"], after={"source": meta["source"], "model": meta["model"], "version": version_no}, trace_id=trace_id(request))
    return {"content_md": content, "sections": sections.model_dump(), "source": meta["source"], "provider": meta["provider"], "model": meta["model"], "version_no": version_no, "published": False, "token_usage": meta["usage"]}


@router.put("/api/v1/jobs/{job_id}/descriptions")
async def edit_jd(job_id: UUID, body: JDEdit, request: Request, conn=Depends(connection), principal: Principal = Depends(require("recruitment.job.update"))):
    await _assert_job(conn, principal, job_id)
    description = await conn.fetchrow("SELECT * FROM recruitment.job_descriptions WHERE job_id = $1", job_id)
    version_no = await conn.fetchval("SELECT COALESCE(MAX(version_no), 0) + 1 FROM recruitment.job_description_versions WHERE job_description_id = $1", description["id"])
    version = await conn.fetchrow(
        """
        INSERT INTO recruitment.job_description_versions (job_description_id, version_no, content_md, source, created_by)
        VALUES ($1,$2,$3,'human',$4) RETURNING *
        """,
        description["id"],
        version_no,
        body.content_md,
        principal.user_id,
    )
    await conn.execute("UPDATE recruitment.job_descriptions SET current_version_id = $2, status = 'draft' WHERE id = $1", description["id"], version["id"])
    await write_audit(conn, principal, "job_description.edited", "job_description", description["id"], after={"version": version_no}, trace_id=trace_id(request))
    return dump(version)


@router.post("/api/v1/jobs/{job_id}/submit")
async def submit_job(job_id: UUID, request: Request, conn=Depends(connection), principal: Principal = Depends(require("recruitment.job.update"))):
    job = await _assert_job(conn, principal, job_id)
    description = await conn.fetchrow("SELECT * FROM recruitment.job_descriptions WHERE job_id = $1", job_id)
    if description["current_version_id"] is None:
        raise bad_request("Save a job description draft before requesting approval")
    approval = await open_approval(conn, workflow_code="job_publication", module="recruitment", entity_type="job_requisition", entity_id=job_id, requester_id=principal.user_id, requester_employee_id=principal.employee_id, payload={"exception": False})
    await conn.execute("UPDATE recruitment.job_requisitions SET status = 'pending_approval', updated_at = now() WHERE id = $1", job_id)
    await conn.execute("UPDATE recruitment.job_descriptions SET status = 'pending_approval' WHERE id = $1", description["id"])
    await write_audit(conn, principal, "job.submitted", "job_requisition", job_id, after={"approval_id": approval["id"]}, trace_id=trace_id(request))
    return {"status": "pending_approval", "approval_id": approval["id"], "publication_status": job["publication_status"]}


@router.post("/api/v1/jobs/{job_id}/decision")
async def decide_job(job_id: UUID, body: DecisionBody, request: Request, conn=Depends(connection), principal: Principal = Depends(require("recruitment.job.approve"))):
    job = await _assert_job(conn, principal, job_id)
    approval = await conn.fetchrow("SELECT * FROM public.approval_requests WHERE entity_type = 'job_requisition' AND entity_id = $1 AND status = 'pending' ORDER BY created_at DESC LIMIT 1", job_id)
    if approval is None:
        raise bad_request("This job is not waiting for approval")
    result = await decide_approval(conn, approval["id"], principal, body.decision, body.notes)
    status = "approved" if result["status"] == "approved" else "rejected" if result["status"] == "rejected" else "pending_approval"
    await conn.execute("UPDATE recruitment.job_requisitions SET status = $2, updated_at = now() WHERE id = $1", job_id, status)
    await conn.execute("UPDATE recruitment.job_descriptions SET status = $2 WHERE job_id = $1", job_id, "approved" if status == "approved" else "draft" if status == "rejected" else "pending_approval")
    await write_audit(conn, principal, "job.approval_decided", "job_requisition", job_id, after={"status": status}, trace_id=trace_id(request))
    return {"status": status, "publication_status": job["publication_status"]}


@router.post("/api/v1/jobs/{job_id}/publish")
async def publish_job(job_id: UUID, request: Request, conn=Depends(connection), principal: Principal = Depends(require("recruitment.job.publish"))):
    job = await _assert_job(conn, principal, job_id)
    description = await conn.fetchrow("SELECT status FROM recruitment.job_descriptions WHERE job_id = $1", job_id)
    if job["status"] != "approved" or description["status"] != "approved":
        raise conflict("HR approval is required before publishing")
    updated = await conn.fetchrow("UPDATE recruitment.job_requisitions SET publication_status = 'published', updated_at = now() WHERE id = $1 RETURNING id, publication_status, status", job_id)
    await write_audit(conn, principal, "job.published", "job_requisition", job_id, after=dump(updated), trace_id=trace_id(request))
    return dump(updated)


async def _skill_names_for_match(conn, candidate_id):
    confirmed = [row["skill_name"] for row in await conn.fetch("SELECT skill_name FROM recruitment.candidate_skills WHERE candidate_id = $1", candidate_id)]
    extracted = [
        row["normalized_name"] or row["original_name"]
        for row in await conn.fetch(
            """
            SELECT s.normalized_name, s.original_name
            FROM resume.resume_extracted_skills s
            JOIN resume.resume_extracted_profiles p ON p.id = s.profile_id
            JOIN resume.resume_documents d ON d.id = p.document_id
            WHERE d.owner_type = 'candidate' AND d.owner_id = $1 AND s.review_status <> 'rejected'
            """,
            candidate_id,
        )
    ]
    names = []
    seen = set()
    for name in confirmed + extracted:
        key = (name or "").strip().lower()
        if not key or key in seen:
            continue
        seen.add(key)
        names.append(name)
    return names


async def _match_application_row(conn, principal, application_id):
    application = await conn.fetchrow("SELECT * FROM recruitment.candidate_applications WHERE id = $1", application_id)
    if application is None:
        raise not_found("Application not found")
    job = await _assert_job(conn, principal, application["job_id"])
    candidate = await conn.fetchrow("SELECT * FROM recruitment.candidates WHERE id = $1", application["candidate_id"])
    skills = await _skill_names_for_match(conn, candidate["id"])
    required = [row["skill_name"] for row in await conn.fetch("SELECT skill_name FROM recruitment.job_skills WHERE job_id = $1 AND requirement = 'required'", job["id"])]
    preferred = [row["skill_name"] for row in await conn.fetch("SELECT skill_name FROM recruitment.job_skills WHERE job_id = $1 AND requirement = 'preferred'", job["id"])]
    education_count = await conn.fetchval("SELECT count(*) FROM recruitment.candidate_education WHERE candidate_id = $1", candidate["id"])
    certification_count = await conn.fetchval("SELECT count(*) FROM recruitment.candidate_certifications WHERE candidate_id = $1", candidate["id"])
    description = await conn.fetchrow(
        """
        SELECT v.content_md FROM recruitment.job_descriptions d
        JOIN recruitment.job_description_versions v ON v.id = d.current_version_id
        WHERE d.job_id = $1
        """,
        job["id"],
    )
    profile = await conn.fetchrow(
        """
        SELECT p.raw_text, p.profile FROM resume.resume_extracted_profiles p
        JOIN resume.resume_documents d ON d.id = p.document_id
        WHERE d.owner_type = 'candidate' AND d.owner_id = $1
        ORDER BY p.created_at DESC LIMIT 1
        """,
        candidate["id"],
    )
    result = compute_match(
        required_skills=required,
        preferred_skills=preferred,
        candidate_skills=skills,
        experience_years=float(candidate["total_experience"]) if candidate["total_experience"] is not None else None,
        experience_min=float(job["experience_min"]) if job["experience_min"] is not None else None,
        experience_max=float(job["experience_max"]) if job["experience_max"] is not None else None,
        job_domains=[],
        candidate_domains=(profile["profile"].get("domains") if profile and profile["profile"] else []) or [],
        certification_count=certification_count,
        education_count=education_count,
        job_text=(description["content_md"] if description else "") or job["title"],
        resume_text=(profile["raw_text"] if profile else "") or "",
        weights=job["match_weights"],
    )
    row = await conn.fetchrow(
        """
        INSERT INTO recruitment.candidate_job_match_scores
        (application_id, overall, criterion_scores, explanation, evidence, model_version, weights)
        VALUES ($1,$2,$3,$4,$5,$6,$7) RETURNING *
        """,
        application_id,
        result["overall"],
        result["criterion_scores"],
        result["explanation"],
        {"matched": result["matched_skills"], "partial": result["partial_skills"], "missing": result["missing_skills"], "lines": result["evidence"]},
        result["model_version"],
        result["weights"],
    )
    payload = dump(row)
    payload["detail"] = result
    payload["hiring_decision"] = None
    payload["job_title"] = job["title"]
    payload["candidate_name"] = candidate["full_name"]
    return payload


@router.get("/api/v1/candidates/insights")
async def candidate_insights(conn=Depends(connection), _: Principal = Depends(require("recruitment.candidate.read"))):
    totals = await conn.fetchrow(
        """
        SELECT count(*) AS candidates,
               count(*) FILTER (WHERE status = 'active') AS active,
               count(*) FILTER (WHERE status = 'hired') AS hired
        FROM recruitment.candidates
        """
    )
    stages = [dump(row) for row in await conn.fetch("SELECT COALESCE(stage, 'applied') AS stage, count(*) AS total FROM recruitment.candidate_applications GROUP BY stage ORDER BY total DESC")]
    scores = await conn.fetchrow(
        """
        SELECT round(avg(overall)::numeric, 1) AS average_score,
               count(*) FILTER (WHERE overall >= 80) AS strong_fit,
               count(*) FILTER (WHERE overall >= 60 AND overall < 80) AS moderate_fit,
               count(*) FILTER (WHERE overall < 60) AS weak_fit,
               count(*) AS scored
        FROM (
            SELECT DISTINCT ON (application_id) overall
            FROM recruitment.candidate_job_match_scores
            ORDER BY application_id, created_at DESC
        ) latest
        """
    )
    skills = [dump(row) for row in await conn.fetch(
        """
        SELECT skill_name AS name, count(*) AS total
        FROM recruitment.candidate_skills
        GROUP BY skill_name
        ORDER BY total DESC
        LIMIT 8
        """
    )]
    extracted = [dump(row) for row in await conn.fetch(
        """
        SELECT COALESCE(s.normalized_name, s.original_name) AS name, count(*) AS total
        FROM resume.resume_extracted_skills s
        JOIN resume.resume_extracted_profiles p ON p.id = s.profile_id
        JOIN resume.resume_documents d ON d.id = p.document_id
        WHERE s.review_status <> 'rejected' AND d.owner_type = 'candidate'
        GROUP BY 1
        ORDER BY total DESC
        LIMIT 8
        """
    )]
    parse_jobs = await conn.fetchrow(
        """
        SELECT count(*) FILTER (WHERE status = 'queued') AS queued,
               count(*) FILTER (WHERE status = 'needs_review') AS needs_review,
               count(*) FILTER (WHERE status = 'failed') AS failed,
               count(*) FILTER (WHERE status = 'confirmed') AS confirmed
        FROM resume.resume_parse_jobs WHERE owner_type = 'candidate'
        """
    )
    recent = [
        dump(row)
        for row in await conn.fetch(
            """
            SELECT a.id, a.stage, a.status, c.full_name, c.id AS candidate_id, j.title, s.overall AS latest_score
            FROM recruitment.candidate_applications a
            JOIN recruitment.candidates c ON c.id = a.candidate_id
            JOIN recruitment.job_requisitions j ON j.id = a.job_id
            LEFT JOIN LATERAL (
                SELECT overall FROM recruitment.candidate_job_match_scores WHERE application_id = a.id ORDER BY created_at DESC LIMIT 1
            ) s ON true
            ORDER BY a.applied_at DESC
            LIMIT 8
            """
        )
    ]
    return {
        "totals": dump(totals),
        "pipeline": stages,
        "scores": dump(scores) or {"average_score": None, "strong_fit": 0, "moderate_fit": 0, "weak_fit": 0, "scored": 0},
        "confirmed_skills": skills,
        "extracted_skills": extracted,
        "parsing": dump(parse_jobs),
        "recent": recent,
    }


@router.get("/api/v1/candidates")
async def list_candidates(page: int = 1, page_size: int = 20, q: str | None = None, conn=Depends(connection), principal: Principal = Depends(require("recruitment.candidate.read"))):
    params = PageParams(page=page, page_size=page_size)
    where = "TRUE"
    values = []
    if q:
        values.append(f"%{q.lower()}%")
        where = "lower(c.full_name) LIKE $1 OR lower(COALESCE(c.email, '')) LIKE $1 OR COALESCE(c.phone, '') LIKE $1"
    total = await conn.fetchval(f"SELECT count(*) FROM recruitment.candidates c WHERE {where}", *values)
    rows = await conn.fetch(
        f"""
        SELECT c.*,
               latest.title AS job_title,
               latest.stage,
               latest.latest_score,
               latest.applied_at
        FROM recruitment.candidates c
        LEFT JOIN LATERAL (
            SELECT j.title, a.stage, a.applied_at, s.overall AS latest_score
            FROM recruitment.candidate_applications a
            JOIN recruitment.job_requisitions j ON j.id = a.job_id
            LEFT JOIN LATERAL (
                SELECT overall FROM recruitment.candidate_job_match_scores
                WHERE application_id = a.id ORDER BY created_at DESC LIMIT 1
            ) s ON true
            WHERE a.candidate_id = c.id
            ORDER BY a.applied_at DESC
            LIMIT 1
        ) latest ON true
        WHERE {where}
        ORDER BY c.created_at DESC
        LIMIT ${len(values)+1} OFFSET ${len(values)+2}
        """,
        *values,
        params.page_size,
        params.offset,
    )
    return page_payload([dump(row) for row in rows], total, params)


@router.post("/api/v1/candidates", status_code=201)
async def create_candidate(body: CandidateBody, request: Request, conn=Depends(connection), principal: Principal = Depends(require("recruitment.candidate.create"))):
    duplicate = None
    if body.email:
        duplicate = await conn.fetchrow("SELECT id, full_name, email FROM recruitment.candidates WHERE lower(email) = lower($1)", body.email)
    if duplicate is None and body.phone:
        duplicate = await conn.fetchrow("SELECT id, full_name, phone FROM recruitment.candidates WHERE phone = $1", body.phone)
    if duplicate:
        raise conflict(f"A candidate already exists: {duplicate['full_name']}")
    async with conn.transaction():
        row = await conn.fetchrow(
            "INSERT INTO recruitment.candidates (full_name, email, phone, source, total_experience, created_by) VALUES ($1,$2,$3,$4,$5,$6) RETURNING *",
            body.full_name,
            body.email.lower() if body.email else None,
            body.phone,
            body.source,
            body.total_experience,
            principal.user_id,
        )
        if body.job_id:
            await conn.execute("INSERT INTO recruitment.candidate_applications (candidate_id, job_id, owner_id) VALUES ($1,$2,$3)", row["id"], body.job_id, principal.user_id)
        await conn.execute("INSERT INTO recruitment.candidate_timeline (candidate_id, event_type, message, actor_id) VALUES ($1,'created','Candidate created',$2)", row["id"], principal.user_id)
        await write_audit(conn, principal, "candidate.created", "candidate", row["id"], after={"full_name": row["full_name"]}, trace_id=trace_id(request))
    return dump(row)


@router.post("/api/v1/candidates/intake", status_code=201)
async def intake_candidate(
    request: Request,
    full_name: str = Form(...),
    email: str | None = Form(None),
    phone: str | None = Form(None),
    source: str | None = Form("manual"),
    job_id: str | None = Form(None),
    file: UploadFile | None = File(None),
    conn=Depends(connection),
    principal: Principal = Depends(require("recruitment.candidate.create", "recruitment.resume.upload")),
):
    parsed_job_id = _parse_optional_uuid(job_id)
    created = await create_candidate(
        CandidateBody(full_name=full_name, email=email or None, phone=phone or None, source=source or "manual", job_id=parsed_job_id),
        request,
        conn,
        principal,
    )
    parse = None
    fit = None
    if file is not None and file.filename:
        stored = await save_upload(file, request.app.state.settings, "candidate-resumes")
        async with conn.transaction():
            parse = await _queue_resume(conn, principal, created["id"], stored, request)
        application = await conn.fetchrow(
            "SELECT id FROM recruitment.candidate_applications WHERE candidate_id = $1 AND ($2::uuid IS NULL OR job_id = $2) ORDER BY applied_at DESC LIMIT 1",
            created["id"],
            parsed_job_id,
        )
        if application and parse and parse.get("status") in {"needs_review", "queued"}:
            try:
                fit = await _match_application_row(conn, principal, application["id"])
            except Exception:
                fit = None
        created = dump(await conn.fetchrow("SELECT * FROM recruitment.candidates WHERE id = $1", created["id"]))
    return {"candidate": created, "parse": parse, "fit": fit, "hiring_decision": None}


@router.get("/api/v1/candidates/{candidate_id}")
async def get_candidate(candidate_id: UUID, conn=Depends(connection), _: Principal = Depends(require("recruitment.candidate.read"))):
    row = await conn.fetchrow("SELECT * FROM recruitment.candidates WHERE id = $1", candidate_id)
    if row is None:
        raise not_found("Candidate not found")
    item = dump(row)
    applications = [
        dump(app)
        for app in await conn.fetch(
            """
            SELECT a.*, j.title, j.location_text, j.responsibilities, j.qualifications, j.experience_min, j.created_at AS job_posted_at,
                   s.overall AS latest_score, s.criterion_scores, s.explanation, s.evidence, s.model_version, s.created_at AS matched_at
            FROM recruitment.candidate_applications a
            JOIN recruitment.job_requisitions j ON j.id = a.job_id
            LEFT JOIN LATERAL (
                SELECT overall, criterion_scores, explanation, evidence, model_version, created_at
                FROM recruitment.candidate_job_match_scores
                WHERE application_id = a.id
                ORDER BY created_at DESC LIMIT 1
            ) s ON true
            WHERE a.candidate_id = $1
            ORDER BY a.applied_at DESC
            """,
            candidate_id,
        )
    ]
    job_ids = [app["job_id"] for app in applications if app.get("job_id")]
    skills_by_job: dict = {}
    if job_ids:
        for skill in await conn.fetch("SELECT job_id, skill_name, requirement FROM recruitment.job_skills WHERE job_id = ANY($1::uuid[])", job_ids):
            skills_by_job.setdefault(str(skill["job_id"]), []).append(dump(skill))
    for app in applications:
        app["job_skills"] = skills_by_job.get(str(app.get("job_id")), [])
    item["applications"] = applications
    if applications:
        item["similar"] = [
            dump(row)
            for row in await conn.fetch(
                """
                SELECT c.id, c.full_name, sc.overall
                FROM recruitment.candidate_applications a
                JOIN recruitment.candidates c ON c.id = a.candidate_id
                LEFT JOIN LATERAL (
                    SELECT overall FROM recruitment.candidate_job_match_scores WHERE application_id = a.id ORDER BY created_at DESC LIMIT 1
                ) sc ON true
                WHERE a.job_id = $1 AND c.id <> $2
                ORDER BY sc.overall DESC NULLS LAST
                LIMIT 5
                """,
                applications[0]["job_id"],
                candidate_id,
            )
        ]
    else:
        item["similar"] = []
    item["skills"] = [dump(skill) for skill in await conn.fetch("SELECT * FROM recruitment.candidate_skills WHERE candidate_id = $1", candidate_id)]
    item["experience"] = [dump(exp) for exp in await conn.fetch("SELECT * FROM recruitment.candidate_experience WHERE candidate_id = $1", candidate_id)]
    item["education"] = [dump(edu) for edu in await conn.fetch("SELECT * FROM recruitment.candidate_education WHERE candidate_id = $1", candidate_id)]
    item["certifications"] = [dump(cert) for cert in await conn.fetch("SELECT * FROM recruitment.candidate_certifications WHERE candidate_id = $1", candidate_id)]
    item["notes"] = [dump(note) for note in await conn.fetch("SELECT * FROM recruitment.candidate_notes WHERE candidate_id = $1 ORDER BY created_at DESC", candidate_id)]
    item["timeline"] = [dump(event) for event in await conn.fetch("SELECT * FROM recruitment.candidate_timeline WHERE candidate_id = $1 ORDER BY created_at DESC", candidate_id)]
    item["resumes"] = [dump(doc) for doc in await conn.fetch("SELECT id, version_no, file_name, content_type, size_bytes, scan_status, is_current, created_at FROM resume.resume_documents WHERE owner_type = 'candidate' AND owner_id = $1 ORDER BY version_no DESC", candidate_id)]
    profile = await conn.fetchrow(
        """
        SELECT p.id, p.job_id, p.document_id, p.profile, p.extraction_method, p.created_at, left(p.raw_text, 4000) AS raw_preview
        FROM resume.resume_extracted_profiles p
        JOIN resume.resume_documents d ON d.id = p.document_id
        WHERE d.owner_type = 'candidate' AND d.owner_id = $1
        ORDER BY p.created_at DESC LIMIT 1
        """,
        candidate_id,
    )
    item["extraction"] = dump(profile) if profile else None
    item["extracted_skills"] = []
    if profile:
        item["extracted_skills"] = [dump(skill) for skill in await conn.fetch("SELECT * FROM resume.resume_extracted_skills WHERE profile_id = $1 ORDER BY confidence DESC NULLS LAST", profile["id"])]
    item["parse_jobs"] = [
        dump(row)
        for row in await conn.fetch(
            """
            SELECT j.id, j.status, j.last_error, j.created_at, j.finished_at, d.file_name
            FROM resume.resume_parse_jobs j
            JOIN resume.resume_documents d ON d.id = j.document_id
            WHERE d.owner_type = 'candidate' AND d.owner_id = $1
            ORDER BY j.created_at DESC
            """,
            candidate_id,
        )
    ]
    return item


async def _queue_resume(conn, principal, candidate_id, stored, request):
    version = await conn.fetchval("SELECT COALESCE(MAX(version_no), 0) + 1 FROM resume.resume_documents WHERE owner_type = 'candidate' AND owner_id = $1", candidate_id)
    await conn.execute("UPDATE resume.resume_documents SET is_current = false WHERE owner_type = 'candidate' AND owner_id = $1", candidate_id)
    document_id = await conn.fetchval(
        """
        INSERT INTO resume.resume_documents (owner_type, owner_id, version_no, file_name, storage_key, content_type, size_bytes, sha256, scan_status, uploaded_by)
        VALUES ('candidate',$1,$2,$3,$4,$5,$6,$7,$8,$9) RETURNING id
        """,
        candidate_id,
        version,
        stored["file_name"],
        stored["storage_key"],
        stored["content_type"],
        stored["size_bytes"],
        stored["sha256"],
        stored["scan_status"],
        principal.user_id,
    )
    job_id = await conn.fetchval(
        "INSERT INTO resume.resume_parse_jobs (document_id, owner_type, idempotency_key) VALUES ($1,'candidate',$2) RETURNING id",
        document_id,
        f"candidate:{candidate_id}:{stored['sha256']}:{version}",
    )
    await conn.execute("INSERT INTO recruitment.candidate_documents (candidate_id, doc_type, file_name, storage_key, content_type, size_bytes, sha256, scan_status) VALUES ($1,'resume',$2,$3,$4,$5,$6,$7)", candidate_id, stored["file_name"], stored["storage_key"], stored["content_type"], stored["size_bytes"], stored["sha256"], stored["scan_status"])
    await write_audit(conn, principal, "candidate.resume_uploaded", "candidate", candidate_id, after={"file_name": stored["file_name"], "scan_status": stored["scan_status"]}, trace_id=trace_id(request))
    result = {"document_id": str(document_id), "job_id": str(job_id), "status": "queued", "scan_status": stored["scan_status"], "skills": [], "extraction_method": None, "error": None}
    try:
        job = await conn.fetchrow("SELECT * FROM resume.resume_parse_jobs WHERE id = $1", job_id)
        document = await conn.fetchrow("SELECT * FROM resume.resume_documents WHERE id = $1", document_id)
        profile = await persist_parsed_resume(conn, request.app.state.settings, job=job, document=document, data=stored["data"])
        result["status"] = "needs_review"
        result["skills"] = dump(profile.get("skills") or [])
        result["extraction_method"] = profile.get("extraction_method")
        result["full_name"] = profile.get("full_name")
        result["email"] = profile.get("email")
        result["note"] = profile.get("ocr_note") or "Skills are suggestions until a recruiter confirms them."
    except Exception as exc:
        await conn.execute(
            "UPDATE resume.resume_parse_jobs SET status = 'failed', finished_at = now(), last_error = $2 WHERE id = $1",
            job_id,
            str(exc)[:500],
        )
        result["status"] = "failed"
        result["error"] = str(exc)[:500]
    return result


@router.get("/api/v1/candidates/{candidate_id}/resumes/{document_id}/content")
async def view_candidate_resume(candidate_id: UUID, document_id: UUID, request: Request, download: bool = False, conn=Depends(connection), _: Principal = Depends(require("recruitment.candidate.read"))):
    document = await conn.fetchrow(
        "SELECT * FROM resume.resume_documents WHERE id = $1 AND owner_type = 'candidate' AND owner_id = $2",
        document_id,
        candidate_id,
    )
    if document is None:
        raise not_found("Resume not found")
    return stored_file_response(request.app.state.settings, document["storage_key"], document["file_name"], document["content_type"], download=download)


@router.post("/api/v1/candidates/{candidate_id}/resumes", status_code=202)
async def upload_resume(candidate_id: UUID, request: Request, file: UploadFile = File(...), conn=Depends(connection), principal: Principal = Depends(require("recruitment.resume.upload"))):
    if await conn.fetchval("SELECT 1 FROM recruitment.candidates WHERE id = $1", candidate_id) is None:
        raise not_found("Candidate not found")
    stored = await save_upload(file, request.app.state.settings, "candidate-resumes")
    async with conn.transaction():
        return await _queue_resume(conn, principal, candidate_id, stored, request)


@router.post("/api/v1/candidates/resumes/bulk", status_code=202)
async def bulk_resumes(request: Request, job_id: UUID | None = None, files: list[UploadFile] = File(...), conn=Depends(connection), principal: Principal = Depends(require("recruitment.resume.upload"))):
    queued = []
    for upload in files:
        stored = await save_upload(upload, request.app.state.settings, "candidate-resumes")
        async with conn.transaction():
            candidate_id = await conn.fetchval(
                "INSERT INTO recruitment.candidates (full_name, source, created_by) VALUES ($1,'bulk_upload',$2) RETURNING id",
                stored["file_name"],
                principal.user_id,
            )
            if job_id:
                await conn.execute("INSERT INTO recruitment.candidate_applications (candidate_id, job_id, owner_id) VALUES ($1,$2,$3)", candidate_id, job_id, principal.user_id)
            queued.append({"candidate_id": str(candidate_id), **await _queue_resume(conn, principal, candidate_id, stored, request)})
    return {"items": queued}


@router.post("/api/v1/candidates/{candidate_id}/extractions/{profile_id}/confirm")
async def confirm_extraction(candidate_id: UUID, profile_id: UUID, body: ConfirmBody, request: Request, conn=Depends(connection), principal: Principal = Depends(require("recruitment.candidate.update"))):
    profile = await conn.fetchrow(
        """
        SELECT p.*, d.owner_id FROM resume.resume_extracted_profiles p
        JOIN resume.resume_documents d ON d.id = p.document_id
        WHERE p.id = $1 AND d.owner_type = 'candidate' AND d.owner_id = $2
        """,
        profile_id,
        candidate_id,
    )
    if profile is None:
        raise not_found("Extraction not found")
    async with conn.transaction():
        if body.apply_contact:
            await conn.execute(
                """
                UPDATE recruitment.candidates
                SET full_name = COALESCE($2, full_name), email = COALESCE($3, email), phone = COALESCE($4, phone),
                    total_experience = COALESCE($5, total_experience), updated_at = now()
                WHERE id = $1
                """,
                candidate_id,
                body.full_name,
                body.email,
                body.phone,
                body.total_experience,
            )
        for item in body.skills:
            extracted = await conn.fetchrow("SELECT * FROM resume.resume_extracted_skills WHERE id = $1 AND profile_id = $2", item.extracted_skill_id, profile_id)
            if extracted is None:
                raise not_found("Extracted skill not found")
            if item.action == "reject":
                await conn.execute("UPDATE resume.resume_extracted_skills SET review_status = 'rejected' WHERE id = $1", extracted["id"])
                continue
            skill_id = item.skill_id or extracted["skill_id"]
            name = extracted["normalized_name"] or extracted["original_name"]
            await conn.execute(
                """
                INSERT INTO recruitment.candidate_skills (candidate_id, skill_id, skill_name, evidence, source, confirmed_by, confirmed_at)
                VALUES ($1,$2,$3,$4,'resume_ai',$5,now())
                ON CONFLICT (candidate_id, skill_name) DO UPDATE SET skill_id = EXCLUDED.skill_id, evidence = EXCLUDED.evidence, confirmed_by = EXCLUDED.confirmed_by, confirmed_at = now()
                """,
                candidate_id,
                skill_id,
                name,
                extracted["evidence"],
                principal.user_id,
            )
            await conn.execute("UPDATE resume.resume_extracted_skills SET review_status = 'confirmed', skill_id = COALESCE($2, skill_id) WHERE id = $1", extracted["id"], skill_id)
        await conn.execute("UPDATE resume.resume_parse_jobs SET status = 'confirmed' WHERE id = $1", profile["job_id"])
        await conn.execute("INSERT INTO recruitment.candidate_timeline (candidate_id, event_type, message, actor_id) VALUES ($1,'resume_confirmed','Recruiter confirmed extracted profile',$2)", candidate_id, principal.user_id)
        await write_audit(conn, principal, "candidate.extraction_confirmed", "candidate", candidate_id, trace_id=trace_id(request))
    return {"status": "confirmed"}


@router.post("/api/v1/applications/{application_id}/match")
async def match_application(application_id: UUID, request: Request, conn=Depends(connection), principal: Principal = Depends(require("recruitment.candidate.read"))):
    payload = await _match_application_row(conn, principal, application_id)
    await write_audit(conn, principal, "candidate.matched", "candidate_application", application_id, after={"overall": payload.get("overall"), "model_version": payload.get("model_version")}, trace_id=trace_id(request))
    return payload


@router.post("/api/v1/candidates/{candidate_id}/fit")
async def fit_candidate(candidate_id: UUID, request: Request, job_id: UUID | None = None, conn=Depends(connection), principal: Principal = Depends(require("recruitment.candidate.read"))):
    application = await conn.fetchrow(
        """
        SELECT id FROM recruitment.candidate_applications
        WHERE candidate_id = $1 AND ($2::uuid IS NULL OR job_id = $2)
        ORDER BY applied_at DESC LIMIT 1
        """,
        candidate_id,
        job_id,
    )
    if application is None:
        if job_id is None:
            raise bad_request("Associate the candidate with a job before scoring JD fit")
        application = await conn.fetchrow(
            "INSERT INTO recruitment.candidate_applications (candidate_id, job_id, owner_id) VALUES ($1,$2,$3) RETURNING id",
            candidate_id,
            job_id,
            principal.user_id,
        )
    payload = await _match_application_row(conn, principal, application["id"])
    await write_audit(conn, principal, "candidate.matched", "candidate_application", application["id"], after={"overall": payload.get("overall")}, trace_id=trace_id(request))
    return payload


@router.get("/api/v1/applications")
async def list_applications(job_id: UUID | None = None, conn=Depends(connection), _: Principal = Depends(require("recruitment.candidate.read"))):
    rows = await conn.fetch(
        """
        SELECT a.id, a.candidate_id, a.job_id, a.stage, a.status, a.applied_at,
               c.full_name, c.email, j.title, j.code,
               s.overall AS latest_score, s.model_version, s.explanation
        FROM recruitment.candidate_applications a
        JOIN recruitment.candidates c ON c.id = a.candidate_id
        JOIN recruitment.job_requisitions j ON j.id = a.job_id
        LEFT JOIN LATERAL (
            SELECT overall, model_version, explanation
            FROM recruitment.candidate_job_match_scores
            WHERE application_id = a.id ORDER BY created_at DESC LIMIT 1
        ) s ON true
        WHERE ($1::uuid IS NULL OR a.job_id = $1)
        ORDER BY a.applied_at DESC
        LIMIT 100
        """,
        job_id,
    )
    return [dump(row) for row in rows]


@router.post("/api/v1/applications/{application_id}/stage")
async def set_application_stage(application_id: UUID, body: StageBody, request: Request, conn=Depends(connection), principal: Principal = Depends(require("recruitment.candidate.update"))):
    if body.stage not in APPLICATION_STAGES:
        raise bad_request("Unknown application stage")
    application = await conn.fetchrow("SELECT * FROM recruitment.candidate_applications WHERE id = $1", application_id)
    if application is None:
        raise not_found("Application not found")
    await _assert_job(conn, principal, application["job_id"])
    status = _status_for_stage(body.stage)
    updated = await conn.fetchrow(
        "UPDATE recruitment.candidate_applications SET stage = $2, status = $3 WHERE id = $1 RETURNING *",
        application_id,
        body.stage,
        status,
    )
    await conn.execute(
        "INSERT INTO recruitment.candidate_timeline (candidate_id, event_type, message, actor_id, metadata) VALUES ($1,'stage_changed',$2,$3,$4)",
        application["candidate_id"],
        f"Stage moved to {body.stage}",
        principal.user_id,
        {"application_id": str(application_id), "stage": body.stage, "notes": body.notes},
    )
    await write_audit(conn, principal, "candidate.stage_changed", "candidate_application", application_id, after={"stage": body.stage, "status": status}, trace_id=trace_id(request))
    return dump(updated)


@router.post("/api/v1/candidates/{candidate_id}/applications", status_code=201)
async def apply_candidate(candidate_id: UUID, body: ApplyBody, request: Request, conn=Depends(connection), principal: Principal = Depends(require("recruitment.candidate.update", "recruitment.candidate.create"))):
    if await conn.fetchval("SELECT 1 FROM recruitment.candidates WHERE id = $1", candidate_id) is None:
        raise not_found("Candidate not found")
    await _assert_job(conn, principal, body.job_id)
    existing = await conn.fetchrow("SELECT id FROM recruitment.candidate_applications WHERE candidate_id = $1 AND job_id = $2", candidate_id, body.job_id)
    if existing:
        raise conflict("This candidate is already associated with the job")
    row = await conn.fetchrow(
        "INSERT INTO recruitment.candidate_applications (candidate_id, job_id, owner_id) VALUES ($1,$2,$3) RETURNING *",
        candidate_id,
        body.job_id,
        principal.user_id,
    )
    await conn.execute(
        "INSERT INTO recruitment.candidate_timeline (candidate_id, event_type, message, actor_id) VALUES ($1,'applied','Associated with a job',$2)",
        candidate_id,
        principal.user_id,
    )
    await write_audit(conn, principal, "candidate.applied", "candidate_application", row["id"], after={"job_id": str(body.job_id)}, trace_id=trace_id(request))
    return dump(row)


@router.post("/api/v1/candidates/{candidate_id}/notes", status_code=201)
async def add_note(candidate_id: UUID, body: NoteBody, request: Request, conn=Depends(connection), principal: Principal = Depends(require("recruitment.candidate.update"))):
    if not body.body.strip():
        raise bad_request("Note cannot be empty")
    if await conn.fetchval("SELECT 1 FROM recruitment.candidates WHERE id = $1", candidate_id) is None:
        raise not_found("Candidate not found")
    row = await conn.fetchrow(
        "INSERT INTO recruitment.candidate_notes (candidate_id, author_id, body) VALUES ($1,$2,$3) RETURNING *",
        candidate_id,
        principal.user_id,
        body.body.strip(),
    )
    await conn.execute(
        "INSERT INTO recruitment.candidate_timeline (candidate_id, event_type, message, actor_id) VALUES ($1,'note','Recruiter note added',$2)",
        candidate_id,
        principal.user_id,
    )
    await write_audit(conn, principal, "candidate.note_added", "candidate", candidate_id, trace_id=trace_id(request))
    return dump(row)


@router.get("/api/v1/recruitment/pipeline")
async def pipeline(conn=Depends(connection), _: Principal = Depends(require("recruitment.candidate.read"))):
    rows = await conn.fetch("SELECT stage, count(*) AS total FROM recruitment.candidate_applications GROUP BY stage ORDER BY stage")
    return [dump(row) for row in rows]
