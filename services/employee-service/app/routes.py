from uuid import UUID

from fastapi import APIRouter, Depends, File, Request, UploadFile
from pydantic import BaseModel, Field

from peoplepulse_auth.principal import Principal
from peoplepulse_authz.deps import get_principal, require
from peoplepulse_authz.scope import Args, employee_filter
from peoplepulse_common.audit import write_audit
from peoplepulse_common.db import connection, trace_id
from peoplepulse_common.errors import bad_request, forbidden, not_found
from peoplepulse_common.files import save_upload, stored_file_response
from peoplepulse_common.paging import PageParams, page_payload
from peoplepulse_common.serializers import dump
from peoplepulse_common.skill_rules import merge_skill_confirmation
from peoplepulse_common.workflow import open_approval
from peoplepulse_messaging.outbox import notify

router = APIRouter()
SELF_FIELDS = {"phone", "personal_email", "address", "emergency_contact_name", "emergency_contact_phone", "preferred_name", "bio", "date_of_birth", "gender"}


class EmployeeBody(BaseModel):
    first_name: str
    last_name: str
    work_email: str
    department_id: UUID | None = None
    designation_id: UUID | None = None
    team_id: UUID | None = None
    manager_id: UUID | None = None
    location_id: UUID | None = None
    employment_type: str = "full_time"
    status: str = "active"
    joining_date: str | None = None
    phone: str | None = None


class SelfProfileBody(BaseModel):
    phone: str | None = None
    personal_email: str | None = None
    address: str | None = None
    emergency_contact_name: str | None = None
    emergency_contact_phone: str | None = None
    preferred_name: str | None = None
    bio: str | None = None


class WorkBody(BaseModel):
    title: str
    organization: str
    start_date: str | None = None
    end_date: str | None = None
    description: str | None = None


class SkillReview(BaseModel):
    extracted_skill_id: UUID
    action: str
    years: float | None = None
    proficiency: str | None = None
    skill_id: UUID | None = None


class SkillReviewBody(BaseModel):
    items: list[SkillReview] = Field(default_factory=list)


def _can_see(principal: Principal, employee_id: UUID, manager_chain: bool) -> bool:
    if principal.has("employee.read") and principal.scope_type == "organization":
        return True
    if principal.employee_id == employee_id:
        return True
    return manager_chain


async def _in_chain(conn, principal: Principal, employee_id: UUID) -> bool:
    if principal.employee_id is None:
        return False
    return bool(
        await conn.fetchval(
            """
            WITH RECURSIVE chain AS (
                SELECT id FROM public.employees WHERE id = $1
                UNION ALL
                SELECT e.id FROM public.employees e JOIN chain c ON e.manager_id = c.id
            )
            SELECT 1 FROM chain WHERE id = $2
            """,
            principal.employee_id,
            employee_id,
        )
    )


@router.get("/api/v1/employees/stats")
async def stats(conn=Depends(connection), principal: Principal = Depends(require("employee.read", "employee.read_team", "employee.read_self"))):
    args = Args()
    clause = employee_filter(principal, args)
    row = await conn.fetchrow(
        f"""
        SELECT count(*) AS total,
               count(*) FILTER (WHERE status = 'active') AS active,
               count(*) FILTER (WHERE status = 'on_leave') AS on_leave
        FROM public.employees e WHERE {clause}
        """,
        *args.values,
    )
    return dump(row)


@router.get("/api/v1/employees")
async def list_employees(page: int = 1, page_size: int = 20, q: str | None = None, status: str | None = None, conn=Depends(connection), principal: Principal = Depends(require("employee.read", "employee.read_team", "employee.read_self"))):
    params = PageParams(page=page, page_size=page_size)
    args = Args()
    filters = [employee_filter(principal, args, "e")]
    if q:
        filters.append(f"(lower(e.first_name || ' ' || e.last_name) LIKE {args.add('%' + q.lower() + '%')} OR lower(e.work_email) LIKE {args.add('%' + q.lower() + '%')} OR lower(e.employee_code) LIKE {args.add('%' + q.lower() + '%')})")
    if status:
        filters.append(f"e.status = {args.add(status)}")
    where = " AND ".join(filters)
    total = await conn.fetchval(f"SELECT count(*) FROM public.employees e WHERE {where}", *args.values)
    limit = args.add(params.page_size)
    offset = args.add(params.offset)
    rows = await conn.fetch(
        f"""
        SELECT e.id, e.employee_code, e.first_name, e.last_name, e.work_email, e.phone, e.status, e.employment_type, e.joining_date,
               d.name AS department, g.name AS designation, m.first_name || ' ' || m.last_name AS manager_name
        FROM public.employees e
        LEFT JOIN public.departments d ON d.id = e.department_id
        LEFT JOIN public.designations g ON g.id = e.designation_id
        LEFT JOIN public.employees m ON m.id = e.manager_id
        WHERE {where}
        ORDER BY e.first_name, e.last_name
        LIMIT {limit} OFFSET {offset}
        """,
        *args.values,
    )
    return page_payload([dump(row) for row in rows], total, params)


@router.get("/api/v1/manager/team")
async def manager_team(conn=Depends(connection), principal: Principal = Depends(require("employee.read_team", "employee.read"))):
    team_sql = """
        SELECT e.id, e.employee_code, e.first_name, e.last_name, e.work_email, e.status, e.employment_type,
               d.name AS department, g.name AS designation,
               (SELECT count(*) FROM public.leave_requests lr WHERE lr.employee_id = e.id AND lr.status IN ('pending_manager', 'pending_hr')) AS pending_leave,
               (SELECT count(*) FROM public.attendance_regularizations ar WHERE ar.employee_id = e.id AND ar.status IN ('pending_manager', 'pending_hr')) AS pending_regularization
        FROM public.employees e
        LEFT JOIN public.departments d ON d.id = e.department_id
        LEFT JOIN public.designations g ON g.id = e.designation_id
        {where}
        ORDER BY e.first_name, e.last_name
        LIMIT 100
        """
    if principal.employee_id:
        rows = await conn.fetch(team_sql.format(where="WHERE e.manager_id = $1"), principal.employee_id)
    elif principal.has("employee.read"):
        rows = await conn.fetch(team_sql.format(where="WHERE e.status <> 'offboarded'"))
    else:
        raise not_found("No employee profile is linked to this user")
    return [dump(row) for row in rows]


@router.get("/api/v1/employees/lookup")
async def lookup(q: str = "", conn=Depends(connection), principal: Principal = Depends(require("interview.schedule", "employee.read", "resource.read", "recruitment.job.create"))):
    rows = await conn.fetch(
        """
        SELECT id, employee_code, first_name, last_name, work_email
        FROM public.employees
        WHERE status <> 'offboarded' AND ($1 = '' OR lower(first_name || ' ' || last_name || ' ' || work_email) LIKE $1)
        ORDER BY first_name LIMIT 20
        """,
        f"%{q.lower()}%",
    )
    return [dump(row) for row in rows]


@router.post("/api/v1/employees", status_code=201)
async def create_employee(body: EmployeeBody, request: Request, conn=Depends(connection), principal: Principal = Depends(require("employee.create"))):
    if body.employment_type not in {"full_time", "contract", "part_time", "intern"}:
        raise bad_request("Unknown employment type")
    async with conn.transaction():
        row = await conn.fetchrow(
            """
            INSERT INTO public.employees
            (employee_code, first_name, last_name, work_email, phone, department_id, designation_id, team_id, manager_id, location_id, employment_type, status, joining_date)
            VALUES ('PP-' || nextval('public.employee_code_seq'), $1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12)
            RETURNING *
            """,
            body.first_name,
            body.last_name,
            body.work_email.lower(),
            body.phone,
            body.department_id,
            body.designation_id,
            body.team_id,
            body.manager_id,
            body.location_id,
            body.employment_type,
            body.status,
            body.joining_date,
        )
        await write_audit(conn, principal, "employee.created", "employee", row["id"], after={"employee_code": row["employee_code"], "work_email": row["work_email"]}, trace_id=trace_id(request))
    return dump(row)


@router.get("/api/v1/employees/me")
async def my_profile(conn=Depends(connection), principal: Principal = Depends(get_principal)):
    if principal.employee_id is None:
        raise not_found("No employee profile is linked to this user")
    return await _detail(conn, principal.employee_id)


@router.patch("/api/v1/employees/me")
async def update_me(body: SelfProfileBody, request: Request, conn=Depends(connection), principal: Principal = Depends(require("employee.update_self"))):
    if principal.employee_id is None:
        raise not_found("No employee profile is linked to this user")
    row = await conn.fetchrow(
        """
        UPDATE public.employees
        SET phone = COALESCE($2, phone), personal_email = COALESCE($3, personal_email), address = COALESCE($4, address),
            emergency_contact_name = COALESCE($5, emergency_contact_name), emergency_contact_phone = COALESCE($6, emergency_contact_phone),
            preferred_name = COALESCE($7, preferred_name), bio = COALESCE($8, bio), updated_at = now()
        WHERE id = $1 RETURNING *
        """,
        principal.employee_id,
        body.phone,
        body.personal_email,
        body.address,
        body.emergency_contact_name,
        body.emergency_contact_phone,
        body.preferred_name,
        body.bio,
    )
    await write_audit(conn, principal, "employee.self_updated", "employee", principal.employee_id, after={key: value for key, value in body.model_dump().items() if value is not None}, trace_id=trace_id(request))
    return dump(row)


@router.get("/api/v1/employees/{employee_id}")
async def get_employee(employee_id: UUID, conn=Depends(connection), principal: Principal = Depends(require("employee.read", "employee.read_team", "employee.read_self"))):
    chain = await _in_chain(conn, principal, employee_id)
    if not _can_see(principal, employee_id, chain and principal.has("employee.read_team")):
        raise forbidden()
    return await _detail(conn, employee_id)


@router.patch("/api/v1/employees/{employee_id}")
async def update_employee(employee_id: UUID, request: Request, conn=Depends(connection), principal: Principal = Depends(require("employee.update"))):
    body = await request.json()
    allowed = {"department_id", "designation_id", "team_id", "manager_id", "location_id", "employment_type", "status", "phone", "joining_date", "exit_date"}
    unknown = set(body) - allowed
    if unknown:
        raise bad_request(f"Fields are not editable here: {', '.join(sorted(unknown))}")
    if "status" in body and body["status"] not in {"active", "on_leave", "probation", "onboarding", "offboarded"}:
        raise bad_request("Unknown status")
    current = await conn.fetchrow("SELECT * FROM public.employees WHERE id = $1", employee_id)
    if current is None:
        raise not_found("Employee not found")
    row = await conn.fetchrow(
        """
        UPDATE public.employees SET
            department_id = COALESCE($2, department_id), designation_id = COALESCE($3, designation_id),
            team_id = COALESCE($4, team_id), manager_id = COALESCE($5, manager_id), location_id = COALESCE($6, location_id),
            employment_type = COALESCE($7, employment_type), status = COALESCE($8, status), phone = COALESCE($9, phone),
            joining_date = COALESCE($10, joining_date), exit_date = COALESCE($11, exit_date), updated_at = now()
        WHERE id = $1 RETURNING *
        """,
        employee_id,
        body.get("department_id"),
        body.get("designation_id"),
        body.get("team_id"),
        body.get("manager_id"),
        body.get("location_id"),
        body.get("employment_type"),
        body.get("status"),
        body.get("phone"),
        body.get("joining_date"),
        body.get("exit_date"),
    )
    await write_audit(conn, principal, "employee.updated", "employee", employee_id, before={"status": current["status"]}, after={"status": row["status"]}, trace_id=trace_id(request))
    return dump(row)


@router.post("/api/v1/employees/me/work-history", status_code=201)
async def add_work(body: WorkBody, request: Request, conn=Depends(connection), principal: Principal = Depends(require("employee.update_self"))):
    row = await conn.fetchrow(
        """
        INSERT INTO public.employee_work_history (employee_id, title, organization, start_date, end_date, description, source)
        VALUES ($1,$2,$3,$4,$5,$6,'self') RETURNING *
        """,
        principal.employee_id,
        body.title,
        body.organization,
        body.start_date,
        body.end_date,
        body.description,
    )
    await write_audit(conn, principal, "employee.work_added", "employee", principal.employee_id, after=dump(row), trace_id=trace_id(request))
    return dump(row)


@router.get("/api/v1/employees/{employee_id}/documents")
async def documents(employee_id: UUID, conn=Depends(connection), principal: Principal = Depends(require("employee.document.read", "employee.document.upload", "employee.read", "employee.read_self"))):
    chain = await _in_chain(conn, principal, employee_id)
    if not _can_see(principal, employee_id, chain and principal.has("employee.read_team", "employee.document.read")):
        raise forbidden()
    rows = await conn.fetch("SELECT id, employee_id, doc_type, file_name, content_type, size_bytes, scan_status, created_at FROM public.employee_documents WHERE employee_id = $1 ORDER BY created_at DESC", employee_id)
    return [dump(row) for row in rows]


@router.post("/api/v1/employees/me/documents", status_code=201)
async def upload_document(request: Request, doc_type: str = "general", file: UploadFile = File(...), conn=Depends(connection), principal: Principal = Depends(require("employee.document.upload"))):
    stored = await save_upload(file, request.app.state.settings, "employee-documents")
    row = await conn.fetchrow(
        """
        INSERT INTO public.employee_documents (employee_id, doc_type, file_name, storage_key, content_type, size_bytes, sha256, scan_status, uploaded_by)
        VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9) RETURNING id, file_name, doc_type, scan_status, created_at
        """,
        principal.employee_id,
        doc_type,
        stored["file_name"],
        stored["storage_key"],
        stored["content_type"],
        stored["size_bytes"],
        stored["sha256"],
        stored["scan_status"],
        principal.user_id,
    )
    await write_audit(conn, principal, "employee.document_uploaded", "employee_document", row["id"], after={"file_name": stored["file_name"], "scan_status": stored["scan_status"]}, trace_id=trace_id(request))
    return dump(row)


@router.get("/api/v1/employees/documents/{document_id}/content")
async def download_document(document_id: UUID, request: Request, download: bool = False, conn=Depends(connection), principal: Principal = Depends(get_principal)):
    row = await conn.fetchrow("SELECT * FROM public.employee_documents WHERE id = $1", document_id)
    if row is None:
        raise not_found("Document not found")
    chain = await _in_chain(conn, principal, row["employee_id"])
    if not _can_see(principal, row["employee_id"], chain and principal.has("employee.document.read", "employee.read_team")):
        raise forbidden()
    return stored_file_response(request.app.state.settings, row["storage_key"], row["file_name"], row["content_type"], download=download)


@router.post("/api/v1/employees/me/resume", status_code=202)
async def upload_resume(request: Request, file: UploadFile = File(...), conn=Depends(connection), principal: Principal = Depends(require("employee.document.upload", "skills.update_self"))):
    if principal.employee_id is None:
        raise not_found("No employee profile is linked to this user")
    stored = await save_upload(file, request.app.state.settings, "resumes")
    async with conn.transaction():
        version = await conn.fetchval("SELECT COALESCE(MAX(version_no), 0) + 1 FROM resume.resume_documents WHERE owner_type = 'employee' AND owner_id = $1", principal.employee_id)
        existing = await conn.fetchrow(
            "SELECT id FROM resume.resume_documents WHERE owner_type = 'employee' AND owner_id = $1 AND sha256 = $2",
            principal.employee_id,
            stored["sha256"],
        )
        await conn.execute("UPDATE resume.resume_documents SET is_current = false WHERE owner_type = 'employee' AND owner_id = $1", principal.employee_id)
        if existing:
            document_id = existing["id"]
            await conn.execute("UPDATE resume.resume_documents SET is_current = true WHERE id = $1", document_id)
        else:
            document_id = await conn.fetchval(
                """
                INSERT INTO resume.resume_documents
                (owner_type, owner_id, version_no, file_name, storage_key, content_type, size_bytes, sha256, scan_status, uploaded_by)
                VALUES ('employee',$1,$2,$3,$4,$5,$6,$7,$8,$9) RETURNING id
                """,
                principal.employee_id,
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
            """
            INSERT INTO resume.resume_parse_jobs (document_id, owner_type, idempotency_key)
            VALUES ($1,'employee',$2) RETURNING id
            """,
            document_id,
            f"employee:{principal.employee_id}:{stored['sha256']}:{version}",
        )
        await write_audit(conn, principal, "employee.resume_uploaded", "resume_document", document_id, after={"file_name": stored["file_name"], "scan_status": stored["scan_status"]}, trace_id=trace_id(request))
    return {"document_id": str(document_id), "job_id": str(job_id), "status": "queued", "scan_status": stored["scan_status"]}


@router.get("/api/v1/employees/me/resumes")
async def my_resumes(conn=Depends(connection), principal: Principal = Depends(require("employee.read_self", "skills.update_self"))):
    rows = await conn.fetch(
        """
        SELECT d.id, d.version_no, d.file_name, d.content_type, d.size_bytes, d.scan_status, d.is_current, d.created_at, j.id AS job_id, j.status AS parse_status, j.last_error
        FROM resume.resume_documents d
        LEFT JOIN LATERAL (
            SELECT id, status, last_error FROM resume.resume_parse_jobs WHERE document_id = d.id ORDER BY created_at DESC LIMIT 1
        ) j ON true
        WHERE d.owner_type = 'employee' AND d.owner_id = $1
        ORDER BY d.version_no DESC
        """,
        principal.employee_id,
    )
    return [dump(row) for row in rows]


async def _employee_resume_document(conn, principal: Principal, employee_id: UUID, document_id: UUID):
    chain = await _in_chain(conn, principal, employee_id)
    if not _can_see(principal, employee_id, chain):
        raise forbidden()
    document = await conn.fetchrow(
        "SELECT * FROM resume.resume_documents WHERE id = $1 AND owner_type = 'employee' AND owner_id = $2",
        document_id,
        employee_id,
    )
    if document is None:
        raise not_found("Resume not found")
    return document


@router.get("/api/v1/employees/me/resumes/{document_id}/content")
async def view_my_resume(document_id: UUID, request: Request, download: bool = False, conn=Depends(connection), principal: Principal = Depends(require("employee.read_self", "skills.update_self"))):
    if principal.employee_id is None:
        raise not_found("No employee profile is linked to this user")
    document = await _employee_resume_document(conn, principal, principal.employee_id, document_id)
    return stored_file_response(request.app.state.settings, document["storage_key"], document["file_name"], document["content_type"], download=download)


@router.get("/api/v1/employees/{employee_id}/resumes")
async def employee_resumes(employee_id: UUID, conn=Depends(connection), principal: Principal = Depends(require("employee.read", "employee.read_team", "employee.read_self"))):
    chain = await _in_chain(conn, principal, employee_id)
    if not _can_see(principal, employee_id, chain):
        raise forbidden()
    rows = await conn.fetch(
        """
        SELECT d.id, d.version_no, d.file_name, d.content_type, d.size_bytes, d.scan_status, d.is_current, d.created_at, j.id AS job_id, j.status AS parse_status, j.last_error
        FROM resume.resume_documents d
        LEFT JOIN LATERAL (
            SELECT id, status, last_error FROM resume.resume_parse_jobs WHERE document_id = d.id ORDER BY created_at DESC LIMIT 1
        ) j ON true
        WHERE d.owner_type = 'employee' AND d.owner_id = $1
        ORDER BY d.version_no DESC
        """,
        employee_id,
    )
    return [dump(row) for row in rows]


@router.get("/api/v1/employees/{employee_id}/resumes/{document_id}/content")
async def view_employee_resume(employee_id: UUID, document_id: UUID, request: Request, download: bool = False, conn=Depends(connection), principal: Principal = Depends(require("employee.read", "employee.read_team", "employee.read_self"))):
    document = await _employee_resume_document(conn, principal, employee_id, document_id)
    return stored_file_response(request.app.state.settings, document["storage_key"], document["file_name"], document["content_type"], download=download)


@router.get("/api/v1/resume-jobs/{job_id}")
async def resume_job(job_id: UUID, conn=Depends(connection), principal: Principal = Depends(get_principal)):
    job = await conn.fetchrow("SELECT * FROM resume.resume_parse_jobs WHERE id = $1", job_id)
    if job is None:
        raise not_found("Parse job not found")
    document = await conn.fetchrow("SELECT * FROM resume.resume_documents WHERE id = $1", job["document_id"])
    if document["owner_type"] == "employee" and document["owner_id"] != principal.employee_id and not principal.has("employee.read", "skills.read_team"):
        raise forbidden()
    if document["owner_type"] == "candidate" and not principal.has("recruitment.candidate.read"):
        raise forbidden()
    profile = await conn.fetchrow("SELECT * FROM resume.resume_extracted_profiles WHERE job_id = $1", job_id)
    skills = []
    if profile:
        skills = [dump(row) for row in await conn.fetch("SELECT * FROM resume.resume_extracted_skills WHERE profile_id = $1 ORDER BY original_name", profile["id"])]
    events = [dump(row) for row in await conn.fetch("SELECT event_type, message, created_at FROM resume.resume_processing_events WHERE job_id = $1 ORDER BY created_at", job_id)]
    return {"job": dump(job), "document": dump({key: document[key] for key in document.keys() if key != "storage_key"}), "profile": dump(profile) if profile else None, "skills": skills, "events": events}


@router.post("/api/v1/employees/me/resume-reviews")
async def review_resume(body: SkillReviewBody, request: Request, conn=Depends(connection), principal: Principal = Depends(require("skills.update_self"))):
    if principal.employee_id is None:
        raise not_found("No employee profile is linked to this user")
    results = []
    async with conn.transaction():
        for item in body.items:
            skill = await conn.fetchrow(
                """
                SELECT s.*, p.job_id FROM resume.resume_extracted_skills s
                JOIN resume.resume_extracted_profiles p ON p.id = s.profile_id
                JOIN resume.resume_documents d ON d.id = p.document_id
                WHERE s.id = $1 AND d.owner_type = 'employee' AND d.owner_id = $2
                """,
                item.extracted_skill_id,
                principal.employee_id,
            )
            if skill is None:
                raise not_found("Extracted skill not found")
            if item.action == "reject":
                await conn.execute("UPDATE resume.resume_extracted_skills SET review_status = 'rejected' WHERE id = $1", skill["id"])
                results.append({"id": str(skill["id"]), "review_status": "rejected"})
                continue
            if item.action not in {"confirm", "edit"}:
                raise bad_request("Action must be confirm, edit, or reject")
            skill_id = item.skill_id or skill["skill_id"]
            if skill_id is None:
                raise bad_request(f"{skill['original_name']} is not mapped to the catalogue. Choose a skill or reject it.")
            catalogue = await conn.fetchrow("SELECT * FROM public.skills WHERE id = $1", skill_id)
            existing = await conn.fetchrow("SELECT * FROM public.employee_skills WHERE employee_id = $1 AND skill_id = $2", principal.employee_id, skill_id)
            merged = merge_skill_confirmation(dump(existing) if existing else None, item.years if item.years is not None else skill.get("years"), item.proficiency, catalogue["requires_validation"])
            if existing and merged["action"] == "preserve_validated":
                await conn.execute(
                    """
                    UPDATE public.employee_skills
                    SET ai_detected_years = COALESCE(ai_detected_years, $2), employee_confirmed_years = COALESCE($3, employee_confirmed_years), evidence = COALESCE(evidence, $4), updated_at = now()
                    WHERE id = $1
                    """,
                    existing["id"],
                    skill.get("years"),
                    item.years,
                    skill["evidence"],
                )
                target_id = existing["id"]
            elif existing:
                await conn.execute(
                    """
                    UPDATE public.employee_skills
                    SET self_proficiency = COALESCE($2, self_proficiency), employee_confirmed_years = $3, years_experience = COALESCE($3, years_experience),
                        ai_detected_years = COALESCE(ai_detected_years, $4), validation_status = $5, source = 'resume_ai', evidence = $6, resume_skill_id = $7, updated_at = now()
                    WHERE id = $1
                    """,
                    existing["id"],
                    merged["self_proficiency"],
                    item.years,
                    skill.get("years"),
                    merged["validation_status"],
                    skill["evidence"],
                    skill["id"],
                )
                target_id = existing["id"]
            else:
                target_id = await conn.fetchval(
                    """
                    INSERT INTO public.employee_skills
                    (employee_id, skill_id, self_proficiency, ai_detected_years, employee_confirmed_years, years_experience, source, validation_status, evidence, resume_skill_id)
                    VALUES ($1,$2,$3,$4,$5,$5,'resume_ai',$6,$7,$8) RETURNING id
                    """,
                    principal.employee_id,
                    skill_id,
                    merged["self_proficiency"],
                    skill.get("years"),
                    item.years,
                    merged["validation_status"],
                    skill["evidence"],
                    skill["id"],
                )
            await conn.execute(
                "INSERT INTO public.employee_skill_history (employee_skill_id, employee_id, skill_id, change_type, before_state, after_state, actor_id) VALUES ($1,$2,$3,$4,$5,$6,$7)",
                target_id,
                principal.employee_id,
                skill_id,
                "employee_confirmation",
                dump(existing) if existing else None,
                merged,
                principal.user_id,
            )
            await conn.execute("UPDATE resume.resume_extracted_skills SET review_status = $2, skill_id = $3 WHERE id = $1", skill["id"], "edited" if item.action == "edit" else "confirmed", skill_id)
            if merged["validation_status"] == "pending_validation":
                await open_approval(
                    conn,
                    workflow_code="skill_validation",
                    module="skills",
                    entity_type="employee_skill",
                    entity_id=target_id,
                    requester_id=principal.user_id,
                    requester_employee_id=principal.employee_id,
                    payload={"skill_id": str(skill_id), "exception": False},
                )
            results.append({"id": str(skill["id"]), "employee_skill_id": str(target_id), "validation_status": merged["validation_status"]})
        await write_audit(conn, principal, "employee.skills_confirmed", "employee", principal.employee_id, after={"count": len(results)}, trace_id=trace_id(request))
        if principal.employee_id:
            manager_user = await conn.fetchval("SELECT user_id FROM public.employees WHERE id = (SELECT manager_id FROM public.employees WHERE id = $1)", principal.employee_id)
            await notify(conn, "public", [manager_user], "Skills awaiting validation", "An employee confirmed resume skill suggestions.", "skills", "employee", principal.employee_id)
    return {"results": results}


async def _detail(conn, employee_id: UUID) -> dict:
    row = await conn.fetchrow(
        """
        SELECT e.*, d.name AS department, g.name AS designation, l.name AS location,
               m.first_name || ' ' || m.last_name AS manager_name
        FROM public.employees e
        LEFT JOIN public.departments d ON d.id = e.department_id
        LEFT JOIN public.designations g ON g.id = e.designation_id
        LEFT JOIN public.locations l ON l.id = e.location_id
        LEFT JOIN public.employees m ON m.id = e.manager_id
        WHERE e.id = $1
        """,
        employee_id,
    )
    if row is None:
        raise not_found("Employee not found")
    payload = dump(row)
    payload["work_history"] = [dump(item) for item in await conn.fetch("SELECT * FROM public.employee_work_history WHERE employee_id = $1 ORDER BY start_date DESC NULLS LAST", employee_id)]
    payload["education"] = [dump(item) for item in await conn.fetch("SELECT * FROM public.employee_education WHERE employee_id = $1", employee_id)]
    payload["certifications"] = [dump(item) for item in await conn.fetch("SELECT * FROM public.employee_certifications WHERE employee_id = $1", employee_id)]
    payload["projects"] = [dump(item) for item in await conn.fetch("SELECT * FROM public.employee_projects WHERE employee_id = $1", employee_id)]
    payload["skills"] = [dump(item) for item in await conn.fetch(
        """
        SELECT es.*, s.name, s.skill_type, s.category
        FROM public.employee_skills es JOIN public.skills s ON s.id = es.skill_id
        WHERE es.employee_id = $1 ORDER BY s.name
        """,
        employee_id,
    )]
    payload["resumes"] = [dump(item) for item in await conn.fetch(
        """
        SELECT d.id, d.version_no, d.file_name, d.content_type, d.size_bytes, d.scan_status, d.is_current, d.created_at
        FROM resume.resume_documents d
        WHERE d.owner_type = 'employee' AND d.owner_id = $1
        ORDER BY d.version_no DESC
        """,
        employee_id,
    )]
    return payload
