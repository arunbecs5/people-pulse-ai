from uuid import UUID

import httpx
from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field

from peoplepulse_auth.principal import Principal
from peoplepulse_authz.deps import require
from peoplepulse_common.audit import write_audit
from peoplepulse_common.db import connection, trace_id
from peoplepulse_common.errors import bad_request, not_found
from peoplepulse_common.serializers import dump

router = APIRouter()


class DepartmentBody(BaseModel):
    name: str = Field(min_length=2)
    code: str = Field(min_length=2)
    parent_id: UUID | None = None


class TeamBody(BaseModel):
    name: str
    department_id: UUID
    manager_employee_id: UUID | None = None


class LocationBody(BaseModel):
    name: str
    timezone: str = "Asia/Kolkata"
    address: str | None = None


class DesignationBody(BaseModel):
    name: str
    level: int = 1


class SettingsBody(BaseModel):
    name: str | None = None
    timezone: str | None = None
    currency: str | None = None
    brand_color: str | None = None
    retention_days: int | None = None


class DecisionBody(BaseModel):
    decision: str
    notes: str | None = None


def _forward_headers(request: Request) -> dict[str, str]:
    return {
        "Authorization": request.headers.get("authorization", ""),
        "X-Request-ID": trace_id(request) or "",
        "X-PeoplePulse-Request": "1",
    }


@router.get("/api/v1/departments")
async def departments(conn=Depends(connection), _: Principal = Depends(require("org.department.read"))):
    rows = await conn.fetch("SELECT * FROM public.departments ORDER BY name")
    return [dump(row) for row in rows]


@router.post("/api/v1/departments", status_code=201)
async def create_department(body: DepartmentBody, request: Request, conn=Depends(connection), principal: Principal = Depends(require("org.department.manage"))):
    row = await conn.fetchrow(
        "INSERT INTO public.departments (name, code, parent_id) VALUES ($1,$2,$3) RETURNING *",
        body.name,
        body.code.upper(),
        body.parent_id,
    )
    await write_audit(conn, principal, "department.created", "department", row["id"], after=dump(row), trace_id=trace_id(request))
    return dump(row)


@router.get("/api/v1/teams")
async def teams(conn=Depends(connection), _: Principal = Depends(require("org.department.read"))):
    rows = await conn.fetch(
        """
        SELECT t.*, d.name AS department_name
        FROM public.teams t JOIN public.departments d ON d.id = t.department_id
        ORDER BY d.name, t.name
        """
    )
    return [dump(row) for row in rows]


@router.post("/api/v1/teams", status_code=201)
async def create_team(body: TeamBody, request: Request, conn=Depends(connection), principal: Principal = Depends(require("org.department.manage"))):
    row = await conn.fetchrow(
        "INSERT INTO public.teams (name, department_id, manager_employee_id) VALUES ($1,$2,$3) RETURNING *",
        body.name,
        body.department_id,
        body.manager_employee_id,
    )
    await write_audit(conn, principal, "team.created", "team", row["id"], after=dump(row), trace_id=trace_id(request))
    return dump(row)


@router.get("/api/v1/locations")
async def locations(conn=Depends(connection), _: Principal = Depends(require("org.department.read"))):
    return [dump(row) for row in await conn.fetch("SELECT * FROM public.locations ORDER BY name")]


@router.post("/api/v1/locations", status_code=201)
async def create_location(body: LocationBody, request: Request, conn=Depends(connection), principal: Principal = Depends(require("org.department.manage"))):
    row = await conn.fetchrow(
        "INSERT INTO public.locations (name, timezone, address) VALUES ($1,$2,$3) RETURNING *",
        body.name,
        body.timezone,
        body.address,
    )
    await write_audit(conn, principal, "location.created", "location", row["id"], after=dump(row), trace_id=trace_id(request))
    return dump(row)


@router.get("/api/v1/designations")
async def designations(conn=Depends(connection), _: Principal = Depends(require("org.department.read"))):
    return [dump(row) for row in await conn.fetch("SELECT * FROM public.designations ORDER BY level, name")]


@router.post("/api/v1/designations", status_code=201)
async def create_designation(body: DesignationBody, request: Request, conn=Depends(connection), principal: Principal = Depends(require("org.department.manage"))):
    row = await conn.fetchrow("INSERT INTO public.designations (name, level) VALUES ($1,$2) RETURNING *", body.name, body.level)
    await write_audit(conn, principal, "designation.created", "designation", row["id"], after=dump(row), trace_id=trace_id(request))
    return dump(row)


@router.get("/api/v1/organization/chart")
async def chart(conn=Depends(connection), _: Principal = Depends(require("org.department.read"))):
    rows = await conn.fetch(
        """
        SELECT e.id, e.employee_code, e.first_name, e.last_name, e.manager_id, e.status,
               d.name AS department, g.name AS designation
        FROM public.employees e
        LEFT JOIN public.departments d ON d.id = e.department_id
        LEFT JOIN public.designations g ON g.id = e.designation_id
        WHERE e.status <> 'offboarded'
        ORDER BY e.first_name
        """
    )
    return [dump(row) for row in rows]


@router.get("/api/v1/settings/organization")
async def get_settings(conn=Depends(connection), _: Principal = Depends(require("org.department.read", "org.settings.manage"))):
    return dump(await conn.fetchrow("SELECT * FROM public.organization_settings WHERE id = 1"))


@router.put("/api/v1/settings/organization")
async def update_settings(body: SettingsBody, request: Request, conn=Depends(connection), principal: Principal = Depends(require("org.settings.manage"))):
    row = await conn.fetchrow(
        """
        UPDATE public.organization_settings
        SET name = COALESCE($1, name), timezone = COALESCE($2, timezone), currency = COALESCE($3, currency),
            brand_color = COALESCE($4, brand_color), retention_days = COALESCE($5, retention_days), updated_at = now()
        WHERE id = 1 RETURNING *
        """,
        body.name,
        body.timezone,
        body.currency,
        body.brand_color,
        body.retention_days,
    )
    await write_audit(conn, principal, "settings.updated", "organization_settings", None, after=dump(row), trace_id=trace_id(request))
    return dump(row)


@router.get("/api/v1/approval-workflows")
async def workflows(conn=Depends(connection), _: Principal = Depends(require("org.department.read", "leave.policy.manage", "identity.permission.read"))):
    rows = await conn.fetch("SELECT * FROM public.approval_workflows ORDER BY name")
    result = []
    for row in rows:
        item = dump(row)
        item["steps"] = [dump(step) for step in await conn.fetch("SELECT * FROM public.approval_workflow_steps WHERE workflow_id = $1 ORDER BY step_order", row["id"])]
        result.append(item)
    return result


@router.get("/api/v1/approvals")
async def approvals(status: str = "pending", conn=Depends(connection), principal: Principal = Depends(require("leave.approve", "attendance.approve", "skills.validate", "recruitment.job.approve", "offer.approve", "resource.approve", "employee.read"))):
    rows = await conn.fetch(
        """
        SELECT ar.*, e.first_name, e.last_name
        FROM public.approval_requests ar
        LEFT JOIN public.employees e ON e.id = ar.requester_employee_id
        WHERE ($1 = 'all' OR ar.status = $1)
        ORDER BY ar.created_at DESC
        LIMIT 100
        """,
        status,
    )
    visible = []
    for row in rows:
        if principal.has("identity.role.manage") or "super_admin" in principal.roles or "admin" in principal.roles or "hr" in principal.roles:
            visible.append(dump(row))
            continue
        step = await conn.fetchrow(
            "SELECT * FROM public.approval_workflow_steps WHERE workflow_id = $1 AND step_order = $2",
            row["workflow_id"],
            row["current_step"],
        )
        if step and step["approver_role_code"] in principal.roles:
            visible.append(dump(row))
            continue
        if principal.employee_id and row["requester_employee_id"]:
            manager_id = await conn.fetchval("SELECT manager_id FROM public.employees WHERE id = $1", row["requester_employee_id"])
            if manager_id == principal.employee_id or row["requester_employee_id"] == principal.employee_id:
                visible.append(dump(row))
    return visible


@router.post("/api/v1/approvals/{approval_id}/decision")
async def proxy_decision(approval_id: UUID, body: DecisionBody, request: Request, conn=Depends(connection), principal: Principal = Depends(require("leave.approve", "attendance.approve", "skills.validate", "recruitment.job.approve", "offer.approve", "resource.approve"))):
    row = await conn.fetchrow("SELECT * FROM public.approval_requests WHERE id = $1", approval_id)
    if row is None:
        raise not_found("Approval request not found")
    settings = request.app.state.settings
    routes = {
        "leave": (settings.leave_url, f"/api/v1/leave/requests/{row['entity_id']}/decision"),
        "attendance": (settings.attendance_url, f"/api/v1/attendance/regularizations/{row['entity_id']}/decision"),
        "skills": (settings.skills_url, f"/api/v1/skills/employee-skills/{row['entity_id']}/decision"),
        "recruitment": (settings.recruitment_url, f"/api/v1/jobs/{row['entity_id']}/decision"),
        "offer": (settings.onboarding_url, f"/api/v1/offers/{row['entity_id']}/decision"),
        "resource": (settings.resource_url, f"/api/v1/allocations/{row['entity_id']}/decision"),
    }
    target = routes.get(row["module"])
    if target is None:
        raise bad_request("This approval module is not routed")
    async with httpx.AsyncClient(timeout=20) as client:
        response = await client.post(f"{target[0].rstrip('/')}{target[1]}", json=body.model_dump(), headers=_forward_headers(request))
    if response.status_code >= 400:
        detail = response.json() if response.headers.get("content-type", "").startswith("application/json") else {"error": {"message": response.text}}
        from fastapi.responses import JSONResponse

        return JSONResponse(status_code=response.status_code, content=detail)
    return response.json()


@router.get("/api/v1/integrations")
async def integrations(conn=Depends(connection), _: Principal = Depends(require("integration.manage", "org.settings.manage"))):
    return [dump(row) for row in await conn.fetch("SELECT id, code, name, category, config, secret_ref, enabled, status, updated_at FROM public.integration_providers ORDER BY name")]


@router.patch("/api/v1/integrations/{code}")
async def update_integration(code: str, request: Request, conn=Depends(connection), principal: Principal = Depends(require("integration.manage"))):
    body = await request.json()
    if "secret" in body or "password" in body or "token" in body:
        raise bad_request("Send a secret_ref environment variable name, not the secret value")
    row = await conn.fetchrow(
        """
        UPDATE public.integration_providers
        SET enabled = COALESCE($2, enabled), status = COALESCE($3, status), secret_ref = COALESCE($4, secret_ref),
            config = COALESCE($5, config), updated_at = now()
        WHERE code = $1 RETURNING id, code, name, category, config, secret_ref, enabled, status
        """,
        code,
        body.get("enabled"),
        body.get("status"),
        body.get("secret_ref"),
        body.get("config"),
    )
    if row is None:
        raise not_found("Integration not found")
    await write_audit(conn, principal, "integration.updated", "integration", row["id"], after=dump(row), trace_id=trace_id(request))
    return dump(row)
