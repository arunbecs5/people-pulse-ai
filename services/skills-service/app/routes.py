from uuid import UUID

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel

from peoplepulse_auth.principal import Principal
from peoplepulse_authz.deps import require
from peoplepulse_authz.scope import Args, employee_filter
from peoplepulse_common.audit import write_audit
from peoplepulse_common.db import connection, trace_id
from peoplepulse_common.errors import bad_request, forbidden, not_found
from peoplepulse_common.serializers import dump
from peoplepulse_ai.gaps import compare_requirement, learning_titles
from peoplepulse_common.workflow import decide_approval
from peoplepulse_messaging.outbox import notify

router = APIRouter()
LEVELS = {"beginner", "intermediate", "advanced", "expert"}


class SkillBody(BaseModel):
    name: str
    skill_type: str
    category: str | None = None
    description: str | None = None
    parent_id: UUID | None = None
    aliases: list[str] = []
    requires_validation: bool = True


class EmployeeSkillBody(BaseModel):
    skill_id: UUID
    self_proficiency: str | None = None
    years_experience: float | None = None
    evidence: str | None = None


class ValidateBody(BaseModel):
    decision: str = "approve"
    manager_proficiency: str | None = None
    comments: str | None = None
    notes: str | None = None


class LearningBody(BaseModel):
    employee_id: UUID | None = None
    skill_id: UUID | None = None
    title: str
    notes: str | None = None


@router.get("/api/v1/skills")
async def catalogue(q: str | None = None, conn=Depends(connection), _: Principal = Depends(require("skills.catalogue.read"))):
    rows = await conn.fetch(
        """
        SELECT s.*, COALESCE(array_agg(a.alias) FILTER (WHERE a.alias IS NOT NULL), '{}') AS aliases
        FROM public.skills s
        LEFT JOIN public.skill_aliases a ON a.skill_id = s.id
        WHERE ($1::text IS NULL OR lower(s.name) LIKE $1)
        GROUP BY s.id ORDER BY s.name
        """,
        f"%{q.lower()}%" if q else None,
    )
    return [dump(row) for row in rows]


@router.post("/api/v1/skills", status_code=201)
async def create_skill(body: SkillBody, request: Request, conn=Depends(connection), principal: Principal = Depends(require("skills.catalogue.manage"))):
    if body.skill_type not in {"technical", "soft"}:
        raise bad_request("Skill type must be technical or soft")
    async with conn.transaction():
        row = await conn.fetchrow(
            """
            INSERT INTO public.skills (name, skill_type, category, description, parent_id, requires_validation)
            VALUES ($1,$2,$3,$4,$5,$6) RETURNING *
            """,
            body.name,
            body.skill_type,
            body.category,
            body.description,
            body.parent_id,
            body.requires_validation,
        )
        for alias in body.aliases:
            await conn.execute("INSERT INTO public.skill_aliases (skill_id, alias) VALUES ($1,$2) ON CONFLICT DO NOTHING", row["id"], alias)
        await write_audit(conn, principal, "skill.created", "skill", row["id"], after={"name": body.name}, trace_id=trace_id(request))
    return dump(row)


@router.get("/api/v1/skills/profiles")
async def profiles(conn=Depends(connection), principal: Principal = Depends(require("skills.read", "skills.read_team", "skills.update_self"))):
    args = Args()
    clause = employee_filter(principal, args, "e")
    rows = await conn.fetch(
        f"""
        SELECT es.*, s.name, s.skill_type, s.category, e.first_name, e.last_name, e.employee_code
        FROM public.employee_skills es
        JOIN public.skills s ON s.id = es.skill_id
        JOIN public.employees e ON e.id = es.employee_id
        WHERE {clause}
        ORDER BY e.first_name, s.name LIMIT 300
        """,
        *args.values,
    )
    return [dump(row) for row in rows]


@router.post("/api/v1/skills/employee-skills", status_code=201)
async def add_self_skill(body: EmployeeSkillBody, request: Request, conn=Depends(connection), principal: Principal = Depends(require("skills.update_self"))):
    if principal.employee_id is None:
        raise not_found("No employee profile is linked to this user")
    if body.self_proficiency and body.self_proficiency not in LEVELS:
        raise bad_request("Unknown proficiency")
    skill = await conn.fetchrow("SELECT * FROM public.skills WHERE id = $1", body.skill_id)
    if skill is None:
        raise not_found("Skill not found")
    status = "pending_validation" if skill["requires_validation"] else "confirmed"
    row = await conn.fetchrow(
        """
        INSERT INTO public.employee_skills (employee_id, skill_id, self_proficiency, years_experience, employee_confirmed_years, source, validation_status, evidence)
        VALUES ($1,$2,$3,$4,$4,'self',$5,$6)
        ON CONFLICT (employee_id, skill_id) DO UPDATE SET
            self_proficiency = EXCLUDED.self_proficiency,
            years_experience = COALESCE(EXCLUDED.years_experience, public.employee_skills.years_experience),
            employee_confirmed_years = COALESCE(EXCLUDED.employee_confirmed_years, public.employee_skills.employee_confirmed_years),
            evidence = COALESCE(EXCLUDED.evidence, public.employee_skills.evidence),
            validation_status = CASE WHEN public.employee_skills.validation_status = 'validated' THEN 'validated' ELSE EXCLUDED.validation_status END,
            updated_at = now()
        RETURNING *
        """,
        principal.employee_id,
        body.skill_id,
        body.self_proficiency,
        body.years_experience,
        status,
        body.evidence,
    )
    await write_audit(conn, principal, "employee_skill.upserted", "employee_skill", row["id"], after=dump(row), trace_id=trace_id(request))
    return dump(row)


@router.get("/api/v1/skills/matrix")
async def matrix(conn=Depends(connection), principal: Principal = Depends(require("skills.read_team", "skills.read"))):
    args = Args()
    clause = employee_filter(principal, args, "e")
    rows = await conn.fetch(
        f"""
        SELECT e.id AS employee_id, e.first_name, e.last_name, s.name AS skill, es.self_proficiency, es.manager_proficiency, es.validation_status
        FROM public.employee_skills es
        JOIN public.employees e ON e.id = es.employee_id
        JOIN public.skills s ON s.id = es.skill_id
        WHERE {clause}
        ORDER BY e.first_name, s.name
        """,
        *args.values,
    )
    return [dump(row) for row in rows]


@router.get("/api/v1/skills/gaps")
async def gaps(project_id: UUID | None = None, employee_id: UUID | None = None, conn=Depends(connection), principal: Principal = Depends(require("skills.read_team", "skills.read"))):
    args = Args()
    clause = employee_filter(principal, args, "e")
    coverage = [dump(row) for row in await conn.fetch(
        f"""
        SELECT s.id, s.name, s.category, count(es.id) FILTER (WHERE es.validation_status IN ('confirmed','validated','pending_validation')) AS people
        FROM public.skills s
        LEFT JOIN public.employee_skills es ON es.skill_id = s.id
        LEFT JOIN public.employees e ON e.id = es.employee_id AND {clause}
        WHERE s.is_active
        GROUP BY s.id
        ORDER BY people ASC, s.name
        LIMIT 50
        """,
        *args.values,
    )]
    people = [dump(row) for row in await conn.fetch(
        f"""
        SELECT e.id, e.first_name, e.last_name, e.employee_code
        FROM public.employees e
        WHERE {clause} AND e.status = 'active'
        ORDER BY e.first_name
        """,
        *args.values,
    )]
    skill_rows = [dump(row) for row in await conn.fetch(
        f"""
        SELECT es.employee_id, s.name, es.self_proficiency, es.manager_proficiency, es.validation_status, es.years_experience
        FROM public.employee_skills es
        JOIN public.skills s ON s.id = es.skill_id
        JOIN public.employees e ON e.id = es.employee_id
        WHERE {clause}
        """,
        *args.values,
    )]
    by_employee: dict[str, list[dict]] = {}
    for row in skill_rows:
        by_employee.setdefault(str(row["employee_id"]), []).append(row)
    requirements = []
    project = None
    if project_id:
        project = await conn.fetchrow("SELECT id, name, status FROM delivery.projects WHERE id = $1", project_id)
        if project is None:
            raise not_found("Project not found")
        requirements = [dump(row) for row in await conn.fetch(
            "SELECT skill_name, min_proficiency, required FROM delivery.project_skill_requirements WHERE project_id = $1",
            project_id,
        )]
    elif employee_id:
        requirements = [{"skill_name": row["name"], "min_proficiency": "intermediate", "required": True} for row in coverage[:8]]
    selected = [person for person in people if not employee_id or str(person["id"]) == str(employee_id)]
    matrix = []
    for person in selected:
        skills = by_employee.get(str(person["id"]), [])
        comparisons = [compare_requirement(req["skill_name"], req.get("min_proficiency"), skills) for req in requirements] if requirements else []
        matrix.append({
            "employee_id": person["id"],
            "first_name": person["first_name"],
            "last_name": person["last_name"],
            "employee_code": person["employee_code"],
            "gaps": comparisons,
            "missing": [item["skill"] for item in comparisons if not item["matched"]],
            "high_gaps": [item["skill"] for item in comparisons if item["gap"] == "High"],
            "recommendations": learning_titles(comparisons),
        })
    team_risks = []
    if requirements:
        for req in requirements:
            holders = [person for person in matrix if req["skill_name"] not in person["missing"]]
            if len(holders) <= 1:
                team_risks.append({"skill": req["skill_name"], "holders": len(holders), "risk": "single_point_of_dependency" if holders else "missing_capability"})
    return {
        "mode": "project" if project_id else "employee" if employee_id else "coverage",
        "coverage": coverage,
        "project": dump(project) if project else None,
        "requirements": requirements,
        "matrix": matrix,
        "team_risks": team_risks,
        "explanation": "Gaps use manager-validated proficiency when present, otherwise self-assessment. AI-detected years are not treated as proficiency.",
    }


@router.post("/api/v1/skills/employee-skills/{skill_row_id}/decision")
async def validate_skill(skill_row_id: UUID, body: ValidateBody, request: Request, conn=Depends(connection), principal: Principal = Depends(require("skills.validate"))):
    row = await conn.fetchrow("SELECT * FROM public.employee_skills WHERE id = $1", skill_row_id)
    if row is None:
        raise not_found("Employee skill not found")
    if row["employee_id"] == principal.employee_id:
        raise forbidden("You cannot validate your own proficiency")
    manager_id = await conn.fetchval("SELECT manager_id FROM public.employees WHERE id = $1", row["employee_id"])
    in_chain = await conn.fetchval(
        """
        WITH RECURSIVE chain AS (
            SELECT id FROM public.employees WHERE id = $1
            UNION ALL SELECT e.id FROM public.employees e JOIN chain c ON e.manager_id = c.id
        ) SELECT 1 FROM chain WHERE id = $2
        """,
        principal.employee_id,
        row["employee_id"],
    )
    if not in_chain and "super_admin" not in principal.roles and "hr" not in principal.roles:
        raise forbidden("You can validate skills only in your reporting chain")
    if body.manager_proficiency and body.manager_proficiency not in LEVELS:
        raise bad_request("Unknown proficiency")
    notes = body.comments or body.notes
    if row["validation_status"] != "validated" and body.decision == "approve" and not body.manager_proficiency:
        raise bad_request("Choose a manager-validated proficiency. AI-detected years are not a proficiency rating.")
    status = "validated" if body.decision == "approve" else "rejected" if body.decision == "reject" else row["validation_status"]
    updated = await conn.fetchrow(
        """
        UPDATE public.employee_skills
        SET manager_proficiency = COALESCE($2, manager_proficiency), comments = COALESCE($3, comments), validation_status = $4, updated_at = now()
        WHERE id = $1 RETURNING *
        """,
        skill_row_id,
        body.manager_proficiency if body.decision == "approve" else row["manager_proficiency"],
        notes,
        status,
    )
    approval = await conn.fetchrow(
        "SELECT id FROM public.approval_requests WHERE entity_type = 'employee_skill' AND entity_id = $1 AND status = 'pending' ORDER BY created_at DESC LIMIT 1",
        skill_row_id,
    )
    if approval:
        await decide_approval(conn, approval["id"], principal, "approve" if body.decision == "approve" else "reject", notes)
    await conn.execute(
        "INSERT INTO public.employee_skill_history (employee_skill_id, employee_id, skill_id, change_type, before_state, after_state, actor_id) VALUES ($1,$2,$3,'manager_validation',$4,$5,$6)",
        skill_row_id,
        row["employee_id"],
        row["skill_id"],
        {"manager_proficiency": row["manager_proficiency"], "validation_status": row["validation_status"]},
        {"manager_proficiency": updated["manager_proficiency"], "validation_status": updated["validation_status"]},
        principal.user_id,
    )
    employee_user = await conn.fetchval("SELECT user_id FROM public.employees WHERE id = $1", row["employee_id"])
    await notify(conn, "public", [employee_user], "Skill validation updated", f"Validation status is now {status}.", "skills", "employee_skill", skill_row_id)
    await write_audit(conn, principal, "employee_skill.validated", "employee_skill", skill_row_id, before={"validation_status": row["validation_status"]}, after=dump(updated), trace_id=trace_id(request))
    return dump(updated)


@router.get("/api/v1/learning-plans")
async def learning_plans(conn=Depends(connection), principal: Principal = Depends(require("skills.update_self", "skills.read_team", "skills.learning.manage"))):
    args = Args()
    clause = employee_filter(principal, args, "e")
    rows = await conn.fetch(
        f"""
        SELECT lp.*, s.name AS skill_name, e.first_name, e.last_name
        FROM public.learning_plans lp
        JOIN public.employees e ON e.id = lp.employee_id
        LEFT JOIN public.skills s ON s.id = lp.skill_id
        WHERE {clause}
        ORDER BY lp.created_at DESC
        """,
        *args.values,
    )
    return [dump(row) for row in rows]


@router.post("/api/v1/learning-plans", status_code=201)
async def create_learning(body: LearningBody, request: Request, conn=Depends(connection), principal: Principal = Depends(require("skills.learning.manage", "skills.update_self"))):
    employee_id = body.employee_id or principal.employee_id
    if employee_id != principal.employee_id and not principal.has("skills.learning.manage", "skills.read_team"):
        raise forbidden()
    row = await conn.fetchrow(
        "INSERT INTO public.learning_plans (employee_id, skill_id, title, notes, recommendation_source) VALUES ($1,$2,$3,$4,'user') RETURNING *",
        employee_id,
        body.skill_id,
        body.title,
        body.notes,
    )
    await write_audit(conn, principal, "learning_plan.created", "learning_plan", row["id"], after=dump(row), trace_id=trace_id(request))
    return dump(row)
