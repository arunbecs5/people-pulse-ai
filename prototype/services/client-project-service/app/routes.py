from datetime import date
from uuid import UUID

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel

from peoplepulse_auth.principal import Principal
from peoplepulse_authz.deps import require
from peoplepulse_common.audit import write_audit
from peoplepulse_common.db import connection, trace_id
from peoplepulse_common.errors import not_found
from peoplepulse_common.serializers import dump

router = APIRouter()


class ClientBody(BaseModel):
    name: str
    industry: str | None = None
    notes: str | None = None
    contact_name: str | None = None
    contact_email: str | None = None


class ContractBody(BaseModel):
    client_id: UUID
    name: str
    start_date: date | None = None
    end_date: date | None = None
    value_amount: float | None = None
    status: str = "draft"


class ProjectBody(BaseModel):
    client_id: UUID
    contract_id: UUID | None = None
    name: str
    status: str = "planned"
    start_date: date | None = None
    end_date: date | None = None
    manager_id: UUID | None = None
    budget: float | None = None
    description: str | None = None
    roles: list[dict] = []


def _hide_commercial(item: dict, principal: Principal, *fields: str) -> dict:
    if not principal.has("delivery.commercial.read"):
        for field in fields:
            item.pop(field, None)
    return item


@router.get("/api/v1/clients")
async def clients(conn=Depends(connection), principal: Principal = Depends(require("delivery.client.read"))):
    rows = await conn.fetch("SELECT * FROM delivery.clients ORDER BY name")
    return [_hide_commercial(dump(row), principal) for row in rows]


@router.post("/api/v1/clients", status_code=201)
async def create_client(body: ClientBody, request: Request, conn=Depends(connection), principal: Principal = Depends(require("delivery.client.manage"))):
    async with conn.transaction():
        row = await conn.fetchrow(
            "INSERT INTO delivery.clients (name, industry, notes, owner_employee_id) VALUES ($1,$2,$3,$4) RETURNING *",
            body.name,
            body.industry,
            body.notes,
            principal.employee_id,
        )
        if body.contact_name:
            await conn.execute(
                "INSERT INTO delivery.client_contacts (client_id, name, email, is_primary) VALUES ($1,$2,$3,true)",
                row["id"],
                body.contact_name,
                body.contact_email,
            )
        await write_audit(conn, principal, "client.created", "client", row["id"], after={"name": body.name}, trace_id=trace_id(request))
    return dump(row)


@router.get("/api/v1/clients/{client_id}")
async def client_detail(client_id: UUID, conn=Depends(connection), principal: Principal = Depends(require("delivery.client.read"))):
    row = await conn.fetchrow("SELECT * FROM delivery.clients WHERE id = $1", client_id)
    if row is None:
        raise not_found("Client not found")
    item = dump(row)
    item["contacts"] = [dump(contact) for contact in await conn.fetch("SELECT * FROM delivery.client_contacts WHERE client_id = $1", client_id)]
    item["contracts"] = [_hide_commercial(dump(contract), principal, "value_amount", "commercial") for contract in await conn.fetch("SELECT * FROM delivery.contracts WHERE client_id = $1", client_id)]
    item["projects"] = [_hide_commercial(dump(project), principal, "budget") for project in await conn.fetch("SELECT * FROM delivery.projects WHERE client_id = $1", client_id)]
    return item


@router.post("/api/v1/contracts", status_code=201)
async def create_contract(body: ContractBody, request: Request, conn=Depends(connection), principal: Principal = Depends(require("delivery.client.manage"))):
    value = body.value_amount if principal.has("delivery.commercial.read") else None
    row = await conn.fetchrow(
        "INSERT INTO delivery.contracts (client_id, name, start_date, end_date, value_amount, status) VALUES ($1,$2,$3,$4,$5,$6) RETURNING *",
        body.client_id,
        body.name,
        body.start_date,
        body.end_date,
        value,
        body.status,
    )
    await write_audit(conn, principal, "contract.created", "contract", row["id"], trace_id=trace_id(request))
    return _hide_commercial(dump(row), principal, "value_amount", "commercial")


@router.get("/api/v1/projects")
async def projects(conn=Depends(connection), principal: Principal = Depends(require("delivery.project.read"))):
    rows = await conn.fetch(
        """
        SELECT p.*, c.name AS client_name FROM delivery.projects p
        JOIN delivery.clients c ON c.id = p.client_id ORDER BY p.name
        """
    )
    return [_hide_commercial(dump(row), principal, "budget") for row in rows]


@router.post("/api/v1/projects", status_code=201)
async def create_project(body: ProjectBody, request: Request, conn=Depends(connection), principal: Principal = Depends(require("delivery.project.manage"))):
    async with conn.transaction():
        row = await conn.fetchrow(
            """
            INSERT INTO delivery.projects (client_id, contract_id, name, status, start_date, end_date, manager_id, budget, description)
            VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9) RETURNING *
            """,
            body.client_id,
            body.contract_id,
            body.name,
            body.status,
            body.start_date,
            body.end_date,
            body.manager_id,
            body.budget if principal.has("delivery.commercial.read") else None,
            body.description,
        )
        for role in body.roles:
            role_id = await conn.fetchval(
                "INSERT INTO delivery.project_roles (project_id, title, headcount, billable, description) VALUES ($1,$2,$3,$4,$5) RETURNING id",
                row["id"],
                role.get("title") or "Contributor",
                role.get("headcount", 1),
                role.get("billable", True),
                role.get("description"),
            )
            for skill in role.get("skills") or []:
                await conn.execute(
                    "INSERT INTO delivery.project_skill_requirements (project_id, role_id, skill_name, required) VALUES ($1,$2,$3,true)",
                    row["id"],
                    role_id,
                    skill,
                )
        await write_audit(conn, principal, "project.created", "project", row["id"], after={"name": body.name}, trace_id=trace_id(request))
    return _hide_commercial(dump(row), principal, "budget")


@router.get("/api/v1/projects/{project_id}")
async def project_detail(project_id: UUID, conn=Depends(connection), principal: Principal = Depends(require("delivery.project.read"))):
    row = await conn.fetchrow("SELECT * FROM delivery.projects WHERE id = $1", project_id)
    if row is None:
        raise not_found("Project not found")
    item = _hide_commercial(dump(row), principal, "budget")
    item["roles"] = [dump(role) for role in await conn.fetch("SELECT * FROM delivery.project_roles WHERE project_id = $1", project_id)]
    item["skills"] = [dump(skill) for skill in await conn.fetch("SELECT * FROM delivery.project_skill_requirements WHERE project_id = $1", project_id)]
    return item
