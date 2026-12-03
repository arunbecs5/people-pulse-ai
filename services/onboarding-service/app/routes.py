import secrets
from datetime import date
from uuid import UUID

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel

from peoplepulse_auth.passwords import hash_password
from peoplepulse_auth.principal import Principal
from peoplepulse_authz.deps import require
from peoplepulse_common.audit import write_audit
from peoplepulse_common.db import connection, trace_id
from peoplepulse_common.errors import bad_request, conflict, not_found
from peoplepulse_common.serializers import dump
from peoplepulse_common.workflow import decide_approval, open_approval
from peoplepulse_messaging.outbox import notify

router = APIRouter()


class OfferBody(BaseModel):
    application_id: UUID
    joining_date: date | None = None
    compensation: dict | None = None
    content_md: str | None = None


class DecisionBody(BaseModel):
    decision: str
    notes: str | None = None


class CandidateResponse(BaseModel):
    decision: str


def _visible(row, principal: Principal) -> dict:
    item = dump(row)
    if not principal.has("offer.compensation.read"):
        item["compensation"] = None
    return item


@router.get("/api/v1/offers")
async def offers(conn=Depends(connection), principal: Principal = Depends(require("offer.read"))):
    rows = await conn.fetch(
        """
        SELECT o.*, c.full_name, j.title
        FROM recruitment.offers o
        JOIN recruitment.candidate_applications a ON a.id = o.application_id
        JOIN recruitment.candidates c ON c.id = a.candidate_id
        JOIN recruitment.job_requisitions j ON j.id = a.job_id
        ORDER BY o.created_at DESC
        """
    )
    return [_visible(row, principal) for row in rows]


@router.post("/api/v1/offers", status_code=201)
async def create_offer(body: OfferBody, request: Request, conn=Depends(connection), principal: Principal = Depends(require("offer.create"))):
    compensation = body.compensation or {}
    if compensation and not principal.has("offer.compensation.read"):
        raise bad_request("Compensation changes require offer compensation permission")
    content = body.content_md or "Offer letter draft. Review compensation and joining details before approval."
    async with conn.transaction():
        row = await conn.fetchrow(
            """
            INSERT INTO recruitment.offers (application_id, joining_date, compensation, created_by, owner_id)
            VALUES ($1,$2,$3,$4,$5) RETURNING *
            """,
            body.application_id,
            body.joining_date,
            compensation,
            principal.user_id,
            principal.employee_id,
        )
        version = await conn.fetchrow(
            "INSERT INTO recruitment.offer_versions (offer_id, version_no, content_md, compensation, created_by) VALUES ($1,1,$2,$3,$4) RETURNING id",
            row["id"],
            content,
            compensation,
            principal.user_id,
        )
        await conn.execute("UPDATE recruitment.offers SET current_version_id = $2 WHERE id = $1", row["id"], version["id"])
        approval = await open_approval(conn, workflow_code="offer_approval", module="offer", entity_type="offer", entity_id=row["id"], requester_id=principal.user_id, requester_employee_id=principal.employee_id, payload={"exception": False})
        await conn.execute("UPDATE recruitment.offers SET approval_request_id = $2, status = 'pending_approval' WHERE id = $1", row["id"], approval["id"])
        await write_audit(conn, principal, "offer.created", "offer", row["id"], trace_id=trace_id(request))
    return {"id": str(row["id"]), "status": "pending_approval"}


@router.post("/api/v1/offers/{offer_id}/decision")
async def decide(offer_id: UUID, body: DecisionBody, request: Request, conn=Depends(connection), principal: Principal = Depends(require("offer.approve"))):
    offer = await conn.fetchrow("SELECT * FROM recruitment.offers WHERE id = $1", offer_id)
    if offer is None or not offer["approval_request_id"]:
        raise not_found("Offer not found")
    result = await decide_approval(conn, offer["approval_request_id"], principal, body.decision, body.notes)
    status = "approved" if result["status"] == "approved" else "rejected" if result["status"] == "rejected" else "pending_approval"
    updated = await conn.fetchrow("UPDATE recruitment.offers SET status = $2, updated_at = now() WHERE id = $1 RETURNING *", offer_id, status)
    await write_audit(conn, principal, "offer.decided", "offer", offer_id, after={"status": status}, trace_id=trace_id(request))
    return _visible(updated, principal)


@router.post("/api/v1/offers/{offer_id}/send")
async def send_offer(offer_id: UUID, request: Request, conn=Depends(connection), principal: Principal = Depends(require("offer.create"))):
    offer = await conn.fetchrow("SELECT * FROM recruitment.offers WHERE id = $1", offer_id)
    if offer is None:
        raise not_found("Offer not found")
    if offer["status"] != "approved":
        raise bad_request("Approve the offer before sending it")
    updated = await conn.fetchrow("UPDATE recruitment.offers SET status = 'sent', updated_at = now() WHERE id = $1 RETURNING *", offer_id)
    await write_audit(conn, principal, "offer.sent", "offer", offer_id, trace_id=trace_id(request))
    return _visible(updated, principal)


@router.post("/api/v1/offers/{offer_id}/response")
async def respond(offer_id: UUID, body: CandidateResponse, request: Request, conn=Depends(connection), principal: Principal = Depends(require("offer.create", "onboarding.manage"))):
    if body.decision not in {"accepted", "rejected", "withdrawn"}:
        raise bad_request("Response must be accepted, rejected, or withdrawn")
    offer = await conn.fetchrow("UPDATE recruitment.offers SET status = $2, updated_at = now() WHERE id = $1 AND status = 'sent' RETURNING *", offer_id, body.decision)
    if offer is None:
        raise bad_request("Only a sent offer can be accepted, rejected, or withdrawn")
    if body.decision == "accepted":
        tasks = ["Collect identity documents", "Create employee record", "Provision accounts", "Schedule induction"]
        for title in tasks:
            await conn.execute(
                "INSERT INTO recruitment.onboarding_tasks (offer_id, title, owner_role) VALUES ($1,$2,$3)",
                offer_id,
                title,
                "hr",
            )
    await write_audit(conn, principal, "offer.response_recorded", "offer", offer_id, after={"decision": body.decision, "recorded_by": "human"}, trace_id=trace_id(request))
    return _visible(offer, principal)


@router.post("/api/v1/offers/{offer_id}/convert-to-employee")
async def convert_to_employee(offer_id: UUID, request: Request, conn=Depends(connection), principal: Principal = Depends(require("onboarding.manage"))):
    offer = await conn.fetchrow(
        """
        SELECT o.*, a.candidate_id, a.job_id, c.full_name, c.email, c.phone,
               j.department_id, j.hiring_manager_id, j.employment_type, j.location_id
        FROM recruitment.offers o
        JOIN recruitment.candidate_applications a ON a.id = o.application_id
        JOIN recruitment.candidates c ON c.id = a.candidate_id
        JOIN recruitment.job_requisitions j ON j.id = a.job_id
        WHERE o.id = $1
        """,
        offer_id,
    )
    if offer is None:
        raise not_found("Offer not found")
    if offer["status"] != "accepted":
        raise bad_request("Only an accepted offer can create an employee record")
    if await conn.fetchval("SELECT 1 FROM recruitment.offer_employee_links WHERE offer_id = $1", offer_id):
        raise conflict("This offer already created an employee")
    email = (offer["email"] or "").strip().lower()
    if not email:
        raise bad_request("The candidate needs an email address before an employee login can be created")
    duplicate = await conn.fetchrow("SELECT id, employee_code FROM public.employees WHERE lower(work_email) = $1", email)
    if duplicate:
        raise conflict(f"An employee already exists for this email: {duplicate['employee_code']}")
    if await conn.fetchval("SELECT 1 FROM identity.users WHERE lower(email) = $1", email):
        raise conflict("A user login already exists for this email")
    parts = (offer["full_name"] or "New Employee").split(None, 1)
    first_name = parts[0]
    last_name = parts[1] if len(parts) > 1 else "Employee"
    password = "Pp-" + secrets.token_urlsafe(8) + "9"
    async with conn.transaction():
        employee = await conn.fetchrow(
            """
            INSERT INTO public.employees
            (employee_code, first_name, last_name, work_email, phone, department_id, manager_id, location_id, employment_type, status, joining_date)
            VALUES ('PP-' || nextval('public.employee_code_seq'), $1,$2,$3,$4,$5,$6,$7,$8,'onboarding',$9)
            RETURNING *
            """,
            first_name,
            last_name,
            email,
            offer["phone"],
            offer["department_id"],
            offer["hiring_manager_id"],
            offer["location_id"],
            offer["employment_type"] or "full_time",
            offer["joining_date"],
        )
        user_id = await conn.fetchval(
            "INSERT INTO identity.users (email, password_hash, full_name, status, employee_id) VALUES ($1,$2,$3,'active',$4) RETURNING id",
            email,
            hash_password(password),
            offer["full_name"],
            employee["id"],
        )
        await conn.execute("UPDATE public.employees SET user_id = $1 WHERE id = $2", user_id, employee["id"])
        await conn.execute(
            """
            INSERT INTO identity.user_roles (user_id, role_id, scope_type)
            SELECT $1, id, 'self' FROM identity.roles WHERE code = 'employee'
            """,
            user_id,
        )
        await conn.execute(
            """
            INSERT INTO recruitment.offer_employee_links (offer_id, candidate_id, employee_id, user_id, created_by)
            VALUES ($1,$2,$3,$4,$5)
            """,
            offer_id,
            offer["candidate_id"],
            employee["id"],
            user_id,
            principal.user_id,
        )
        await conn.execute("UPDATE recruitment.candidates SET status = 'hired', updated_at = now() WHERE id = $1", offer["candidate_id"])
        await conn.execute("UPDATE recruitment.candidate_applications SET status = 'hired', stage = 'hired' WHERE id = $1", offer["application_id"])
        await conn.execute(
            """
            UPDATE recruitment.onboarding_tasks
            SET status = 'done', completed_at = now(), employee_id = $2
            WHERE offer_id = $1 AND title = 'Create employee record' AND status = 'open'
            """,
            offer_id,
            employee["id"],
        )
        await write_audit(
            conn,
            principal,
            "employee.onboarded",
            "employee",
            employee["id"],
            after={"offer_id": str(offer_id), "candidate_id": str(offer["candidate_id"]), "employee_code": employee["employee_code"]},
            trace_id=trace_id(request),
        )
        await notify(conn, "recruitment", [principal.user_id], "Employee created from offer", employee["employee_code"], "onboarding", "employee", employee["id"])
    return {
        "employee_id": str(employee["id"]),
        "employee_code": employee["employee_code"],
        "user_id": str(user_id),
        "email": email,
        "temporary_password": password,
        "note": "Share this password out of band. It is returned once and is not stored in plaintext.",
    }


@router.get("/api/v1/onboarding-tasks")
async def tasks(conn=Depends(connection), _: Principal = Depends(require("onboarding.manage", "offer.read"))):
    return [dump(row) for row in await conn.fetch("SELECT * FROM recruitment.onboarding_tasks ORDER BY created_at DESC")]


@router.post("/api/v1/onboarding-tasks/{task_id}/complete")
async def complete(task_id: UUID, request: Request, conn=Depends(connection), principal: Principal = Depends(require("onboarding.manage"))):
    row = await conn.fetchrow("UPDATE recruitment.onboarding_tasks SET status = 'done', completed_at = now() WHERE id = $1 RETURNING *", task_id)
    if row is None:
        raise not_found("Task not found")
    await notify(conn, "recruitment", [principal.user_id], "Onboarding task completed", row["title"], "onboarding", "onboarding_task", task_id)
    await write_audit(conn, principal, "onboarding.completed", "onboarding_task", task_id, trace_id=trace_id(request))
    return dump(row)
