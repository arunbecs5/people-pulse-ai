from datetime import date
from uuid import UUID

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel

from peoplepulse_auth.principal import Principal
from peoplepulse_authz.deps import require
from peoplepulse_common.audit import write_audit
from peoplepulse_common.db import connection, trace_id
from peoplepulse_common.errors import bad_request, conflict, not_found
from peoplepulse_common.serializers import dump
from peoplepulse_ai.gaps import compare_requirement
from peoplepulse_common.workflow import decide_approval, open_approval
from peoplepulse_messaging.outbox import notify

router = APIRouter()


class AllocationBody(BaseModel):
    employee_id: UUID
    project_id: UUID
    role_id: UUID | None = None
    allocation_pct: float
    start_date: date
    end_date: date
    billable: bool = True
    notes: str | None = None


class DecisionBody(BaseModel):
    decision: str
    notes: str | None = None


class BackupBody(BaseModel):
    employee_id: UUID
    backup_employee_id: UUID
    project_id: UUID | None = None
    notes: str | None = None


@router.get("/api/v1/allocations")
async def allocations(conn=Depends(connection), _: Principal = Depends(require("resource.read"))):
    rows = await conn.fetch(
        """
        SELECT a.*, e.first_name, e.last_name, p.name AS project_name
        FROM delivery.resource_allocations a
        JOIN public.employees e ON e.id = a.employee_id
        JOIN delivery.projects p ON p.id = a.project_id
        ORDER BY a.start_date DESC
        """
    )
    return [dump(row) for row in rows]


@router.post("/api/v1/allocations", status_code=201)
async def propose(body: AllocationBody, request: Request, conn=Depends(connection), principal: Principal = Depends(require("resource.allocate"))):
    if body.end_date < body.start_date or body.allocation_pct <= 0 or body.allocation_pct > 100:
        raise bad_request("Check the allocation percentage and dates")
    overlap = await conn.fetchval(
        """
        SELECT COALESCE(SUM(allocation_pct), 0) FROM delivery.resource_allocations
        WHERE employee_id = $1 AND status IN ('approved', 'active')
          AND daterange(start_date, end_date, '[]') && daterange($2::date, $3::date, '[]')
        """,
        body.employee_id,
        body.start_date,
        body.end_date,
    )
    if float(overlap) + body.allocation_pct > 100:
        raise conflict(f"This allocation conflicts with existing commitments ({float(overlap)}% already committed)")
    async with conn.transaction():
        row = await conn.fetchrow(
            """
            INSERT INTO delivery.resource_allocations
            (employee_id, project_id, role_id, allocation_pct, start_date, end_date, billable, notes, status, created_by)
            VALUES ($1,$2,$3,$4,$5,$6,$7,$8,'proposed',$9) RETURNING *
            """,
            body.employee_id,
            body.project_id,
            body.role_id,
            body.allocation_pct,
            body.start_date,
            body.end_date,
            body.billable,
            body.notes,
            principal.user_id,
        )
        approval = await open_approval(conn, workflow_code="resource_allocation", module="resource", entity_type="resource_allocation", entity_id=row["id"], requester_id=principal.user_id, requester_employee_id=principal.employee_id, payload={"exception": False})
        await notify(conn, "delivery", [], "Allocation proposed", "A resource allocation is waiting for confirmation.", "resource", "resource_allocation", row["id"])
        await write_audit(conn, principal, "allocation.proposed", "resource_allocation", row["id"], after={"approval_id": approval["id"], "status": "proposed"}, trace_id=trace_id(request))
    return dump(row)


@router.post("/api/v1/allocations/{allocation_id}/decision")
async def decide(allocation_id: UUID, body: DecisionBody, request: Request, conn=Depends(connection), principal: Principal = Depends(require("resource.approve"))):
    row = await conn.fetchrow("SELECT * FROM delivery.resource_allocations WHERE id = $1", allocation_id)
    if row is None:
        raise not_found("Allocation not found")
    if row["status"] != "proposed":
        raise bad_request("Only a proposed allocation can be confirmed")
    approval = await conn.fetchrow("SELECT id FROM public.approval_requests WHERE entity_type = 'resource_allocation' AND entity_id = $1 AND status = 'pending' ORDER BY created_at DESC LIMIT 1", allocation_id)
    if approval:
        result = await decide_approval(conn, approval["id"], principal, body.decision, body.notes)
        if result["status"] == "pending":
            return {"status": "pending", "allocation_id": str(allocation_id)}
        approved = result["status"] == "approved"
    else:
        approved = body.decision == "approve"
    status = "active" if approved else "rejected"
    updated = await conn.fetchrow(
        "UPDATE delivery.resource_allocations SET status = $2, approved_by = $3 WHERE id = $1 RETURNING *",
        allocation_id,
        status,
        principal.user_id if approved else None,
    )
    employee_user = await conn.fetchval("SELECT user_id FROM public.employees WHERE id = $1", row["employee_id"])
    await notify(conn, "delivery", [employee_user], "Allocation updated", f"Allocation status is {status}.", "resource", "resource_allocation", allocation_id)
    await write_audit(conn, principal, "allocation.decided", "resource_allocation", allocation_id, after={"status": status}, trace_id=trace_id(request))
    return dump(updated)


@router.get("/api/v1/resources/match")
async def match(project_id: UUID, conn=Depends(connection), _: Principal = Depends(require("resource.read"))):
    project = await conn.fetchrow("SELECT id, name, status FROM delivery.projects WHERE id = $1", project_id)
    if project is None:
        raise not_found("Project not found")
    requirements = [dump(row) for row in await conn.fetch(
        "SELECT skill_name, min_proficiency, required FROM delivery.project_skill_requirements WHERE project_id = $1",
        project_id,
    )]
    people = await conn.fetch(
        """
        SELECT e.id, e.first_name, e.last_name, e.employee_code,
               COALESCE(SUM(a.allocation_pct) FILTER (WHERE a.status IN ('approved','active') AND current_date BETWEEN a.start_date AND a.end_date), 0) AS allocated_pct
        FROM public.employees e
        LEFT JOIN delivery.resource_allocations a ON a.employee_id = e.id
        WHERE e.status = 'active'
        GROUP BY e.id
        ORDER BY allocated_pct, e.first_name
        """
    )
    matches = []
    for person in people:
        skills = [dump(row) for row in await conn.fetch(
            """
            SELECT s.name, es.self_proficiency, es.manager_proficiency, es.validation_status
            FROM public.employee_skills es JOIN public.skills s ON s.id = es.skill_id
            WHERE es.employee_id = $1 AND es.validation_status <> 'rejected'
            """,
            person["id"],
        )]
        comparisons = [compare_requirement(req["skill_name"], req.get("min_proficiency"), skills) for req in requirements]
        matched = [item for item in comparisons if item["matched"] and item["gap"] != "High"]
        available = max(0, 100 - float(person["allocated_pct"]))
        matches.append({
            **dump(person),
            "available_pct": available,
            "skill_match": comparisons,
            "matched_skills": [item["skill"] for item in matched],
            "missing_skills": [item["skill"] for item in comparisons if not item["matched"]],
            "partial_skills": [item["skill"] for item in comparisons if item["matched"] and item["gap"] != "None"],
            "fit": "full" if comparisons and not any(item["gap"] != "None" for item in comparisons) else "partial" if matched else "none",
            "explanation": "Recommendations use confirmed or validated skills and current allocation. A resource manager must confirm any allocation.",
        })
    matches.sort(key=lambda item: (0 if item["fit"] == "full" else 1 if item["fit"] == "partial" else 2, -item["available_pct"]))
    return {"project": dump(project), "requirements": requirements, "matches": matches, "decision": None}


@router.get("/api/v1/resources/search")
async def search(skill: str = "", min_available: float = 20, conn=Depends(connection), _: Principal = Depends(require("resource.read"))):
    rows = await conn.fetch(
        """
        SELECT e.id, e.first_name, e.last_name, e.employee_code,
               COALESCE(SUM(a.allocation_pct) FILTER (WHERE a.status = 'active' AND current_date BETWEEN a.start_date AND a.end_date), 0) AS allocated_pct,
               COALESCE(array_agg(DISTINCT s.name) FILTER (WHERE s.name IS NOT NULL), '{}') AS skills
        FROM public.employees e
        LEFT JOIN delivery.resource_allocations a ON a.employee_id = e.id
        LEFT JOIN public.employee_skills es ON es.employee_id = e.id AND es.validation_status <> 'rejected'
        LEFT JOIN public.skills s ON s.id = es.skill_id
        WHERE e.status = 'active'
        GROUP BY e.id
        HAVING ($1 = '' OR $1 = ANY(COALESCE(array_agg(DISTINCT lower(s.name)) FILTER (WHERE s.name IS NOT NULL), '{}')))
           AND (100 - COALESCE(SUM(a.allocation_pct) FILTER (WHERE a.status = 'active' AND current_date BETWEEN a.start_date AND a.end_date), 0)) >= $2
        ORDER BY allocated_pct, e.first_name
        LIMIT 50
        """,
        skill.lower(),
        min_available,
    )
    return [dump(row) for row in rows]


@router.get("/api/v1/utilization/summary")
async def summary(conn=Depends(connection), _: Principal = Depends(require("resource.read", "resource.forecast"))):
    row = await conn.fetchrow(
        """
        WITH active AS (
            SELECT e.id,
                   COALESCE(SUM(a.allocation_pct) FILTER (WHERE a.status = 'active' AND a.billable AND current_date BETWEEN a.start_date AND a.end_date), 0) AS billable,
                   COALESCE(SUM(a.allocation_pct) FILTER (WHERE a.status = 'active' AND current_date BETWEEN a.start_date AND a.end_date), 0) AS allocated
            FROM public.employees e
            LEFT JOIN delivery.resource_allocations a ON a.employee_id = e.id
            WHERE e.status = 'active'
            GROUP BY e.id
        )
        SELECT count(*) AS people,
               count(*) FILTER (WHERE allocated = 0) AS bench,
               COALESCE(AVG(billable), 0) AS average_billable,
               COALESCE(AVG(allocated), 0) AS average_allocated
        FROM active
        """
    )
    return {**dump(row), "method": "current_allocations"}


@router.post("/api/v1/utilization/recalculate")
async def recalculate(request: Request, conn=Depends(connection), principal: Principal = Depends(require("resource.forecast", "resource.approve"))):
    async with conn.transaction():
        await conn.execute("DELETE FROM delivery.utilization_records WHERE period_start = date_trunc('month', current_date)::date")
        await conn.execute(
            """
            INSERT INTO delivery.utilization_records (employee_id, period_start, period_end, billable_pct, allocated_pct)
            SELECT e.id, date_trunc('month', current_date)::date, (date_trunc('month', current_date) + interval '1 month - 1 day')::date,
                   COALESCE(SUM(a.allocation_pct) FILTER (WHERE a.billable), 0), COALESCE(SUM(a.allocation_pct), 0)
            FROM public.employees e
            LEFT JOIN delivery.resource_allocations a ON a.employee_id = e.id AND a.status = 'active' AND current_date BETWEEN a.start_date AND a.end_date
            WHERE e.status = 'active'
            GROUP BY e.id
            """
        )
        await conn.execute(
            """
            INSERT INTO delivery.capacity_snapshots (department_id, snapshot_date, total_capacity, allocated, bench)
            SELECT e.department_id, current_date, count(*) * 100,
                   COALESCE(SUM(u.allocated_pct), 0),
                   COALESCE(SUM(CASE WHEN u.allocated_pct = 0 THEN 100 ELSE 0 END), 0)
            FROM public.employees e
            LEFT JOIN delivery.utilization_records u ON u.employee_id = e.id AND u.period_start = date_trunc('month', current_date)::date
            WHERE e.status = 'active'
            GROUP BY e.department_id
            """
        )
        await write_audit(conn, principal, "utilization.recalculated", "utilization", None, trace_id=trace_id(request))
    return {"status": "recalculated"}


@router.get("/api/v1/utilization/forecast")
async def forecast(conn=Depends(connection), _: Principal = Depends(require("resource.read", "resource.forecast"))):
    rows = await conn.fetch(
        """
        SELECT horizon, COALESCE(SUM(allocation_pct), 0) AS committed_pct, count(DISTINCT employee_id) AS people
        FROM (
            SELECT employee_id, allocation_pct, 30 AS horizon FROM delivery.resource_allocations
            WHERE status IN ('active', 'approved') AND daterange(start_date, end_date, '[]') && daterange(current_date, current_date + 30, '[]')
            UNION ALL
            SELECT employee_id, allocation_pct, 60 FROM delivery.resource_allocations
            WHERE status IN ('active', 'approved') AND daterange(start_date, end_date, '[]') && daterange(current_date, current_date + 60, '[]')
            UNION ALL
            SELECT employee_id, allocation_pct, 90 FROM delivery.resource_allocations
            WHERE status IN ('active', 'approved') AND daterange(start_date, end_date, '[]') && daterange(current_date, current_date + 90, '[]')
        ) horizons
        GROUP BY horizon ORDER BY horizon
        """
    )
    return {"method": "allocation_horizon", "horizons": [dump(row) for row in rows]}


@router.post("/api/v1/backups", status_code=201)
async def backup(body: BackupBody, request: Request, conn=Depends(connection), principal: Principal = Depends(require("resource.allocate"))):
    row = await conn.fetchrow(
        "INSERT INTO delivery.backup_resource_mappings (employee_id, backup_employee_id, project_id, notes) VALUES ($1,$2,$3,$4) RETURNING *",
        body.employee_id,
        body.backup_employee_id,
        body.project_id,
        body.notes,
    )
    await write_audit(conn, principal, "backup.mapped", "backup_resource", row["id"], trace_id=trace_id(request))
    return dump(row)
