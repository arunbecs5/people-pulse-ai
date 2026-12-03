from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel

from peoplepulse_auth.principal import Principal
from peoplepulse_authz.deps import require
from peoplepulse_authz.scope import Args, employee_filter
from peoplepulse_common.audit import write_audit
from peoplepulse_common.dates import count_leave_days
from peoplepulse_common.db import connection, trace_id
from peoplepulse_common.errors import bad_request, forbidden, not_found
from peoplepulse_common.serializers import dump
from peoplepulse_common.workflow import decide_approval, open_approval
from peoplepulse_messaging.outbox import notify

router = APIRouter()


class LeaveRequestBody(BaseModel):
    leave_type_id: UUID
    start_date: date
    end_date: date
    reason: str | None = None


class DecisionBody(BaseModel):
    decision: str
    notes: str | None = None


class HolidayBody(BaseModel):
    name: str
    holiday_date: date
    location_id: UUID | None = None


class LeaveTypeBody(BaseModel):
    code: str
    name: str
    paid: bool = True
    annual_allowance: float = 0


async def _ensure_balances(conn, employee_id: UUID, year: int) -> None:
    await conn.execute(
        """
        INSERT INTO public.leave_balances (employee_id, leave_type_id, year, allocated)
        SELECT $1, id, $2, annual_allowance FROM public.leave_types
        ON CONFLICT (employee_id, leave_type_id, year) DO NOTHING
        """,
        employee_id,
        year,
    )


@router.get("/api/v1/leave/stats")
async def stats(conn=Depends(connection), _: Principal = Depends(require("leave.read", "leave.read_team", "leave.approve"))):
    row = await conn.fetchrow("SELECT count(*) FILTER (WHERE status = 'pending_manager') AS pending_manager, count(*) FILTER (WHERE status = 'pending_hr') AS pending_hr FROM public.leave_requests")
    return dump(row)


@router.get("/api/v1/leave/types")
async def types(conn=Depends(connection), _: Principal = Depends(require("leave.read", "leave.policy.manage"))):
    return [dump(row) for row in await conn.fetch("SELECT * FROM public.leave_types ORDER BY name")]


@router.post("/api/v1/leave/types", status_code=201)
async def create_type(body: LeaveTypeBody, request: Request, conn=Depends(connection), principal: Principal = Depends(require("leave.policy.manage"))):
    row = await conn.fetchrow(
        "INSERT INTO public.leave_types (code, name, paid, annual_allowance) VALUES ($1,$2,$3,$4) RETURNING *",
        body.code,
        body.name,
        body.paid,
        body.annual_allowance,
    )
    await write_audit(conn, principal, "leave_type.created", "leave_type", row["id"], after=dump(row), trace_id=trace_id(request))
    return dump(row)


@router.get("/api/v1/leave/balances")
async def balances(employee_id: UUID | None = None, conn=Depends(connection), principal: Principal = Depends(require("leave.read", "leave.read_team"))):
    target = employee_id or principal.employee_id
    if target is None:
        raise not_found("No employee profile is linked to this user")
    if target != principal.employee_id and not principal.has("leave.read_team", "leave.balance.manage"):
        raise forbidden()
    year = datetime.now().year
    await _ensure_balances(conn, target, year)
    rows = await conn.fetch(
        """
        SELECT b.*, t.name, t.code FROM public.leave_balances b
        JOIN public.leave_types t ON t.id = b.leave_type_id
        WHERE b.employee_id = $1 AND b.year = $2 ORDER BY t.name
        """,
        target,
        year,
    )
    return [dump(row) for row in rows]


@router.get("/api/v1/leave/requests")
async def requests(conn=Depends(connection), principal: Principal = Depends(require("leave.read", "leave.read_team", "leave.approve"))):
    args = Args()
    clause = employee_filter(principal, args, "e")
    rows = await conn.fetch(
        f"""
        SELECT r.*, e.first_name, e.last_name, e.employee_code, t.name AS leave_type
        FROM public.leave_requests r
        JOIN public.employees e ON e.id = r.employee_id
        JOIN public.leave_types t ON t.id = r.leave_type_id
        WHERE {clause}
        ORDER BY r.created_at DESC LIMIT 200
        """,
        *args.values,
    )
    return [dump(row) for row in rows]


@router.post("/api/v1/leave/requests", status_code=201)
async def create_request(body: LeaveRequestBody, request: Request, conn=Depends(connection), principal: Principal = Depends(require("leave.request"))):
    if principal.employee_id is None:
        raise not_found("No employee profile is linked to this user")
    if body.end_date < body.start_date:
        raise bad_request("End date is before the start date")
    holidays = {row["holiday_date"] for row in await conn.fetch("SELECT holiday_date FROM public.holidays")}
    days = count_leave_days(body.start_date, body.end_date, holidays)
    if days <= 0:
        raise bad_request("The selected dates do not include a working day")
    policy = await conn.fetchrow("SELECT rules FROM public.leave_policies WHERE leave_type_id = $1 AND active ORDER BY id LIMIT 1", body.leave_type_id)
    rules = (policy["rules"] if policy else {}) or {}
    year = body.start_date.year
    await _ensure_balances(conn, principal.employee_id, year)
    balance = await conn.fetchrow("SELECT * FROM public.leave_balances WHERE employee_id = $1 AND leave_type_id = $2 AND year = $3", principal.employee_id, body.leave_type_id, year)
    remaining = Decimal(str(balance["allocated"])) - Decimal(str(balance["used"])) - Decimal(str(balance["pending"])) if balance else Decimal(0)
    exception = bool(days > Decimal(str(rules.get("exception_if_days_gt", 5))) or (rules.get("exception_if_balance_exceeded", True) and days > remaining))
    async with conn.transaction():
        row = await conn.fetchrow(
            """
            INSERT INTO public.leave_requests (employee_id, leave_type_id, start_date, end_date, days, reason, status)
            VALUES ($1,$2,$3,$4,$5,$6,'pending_manager') RETURNING *
            """,
            principal.employee_id,
            body.leave_type_id,
            body.start_date,
            body.end_date,
            days,
            body.reason,
        )
        approval = await open_approval(
            conn,
            workflow_code="leave_request",
            module="leave",
            entity_type="leave_request",
            entity_id=row["id"],
            requester_id=principal.user_id,
            requester_employee_id=principal.employee_id,
            payload={"exception": exception, "days": float(days)},
        )
        await conn.execute("UPDATE public.leave_requests SET approval_request_id = $2 WHERE id = $1", row["id"], approval["id"])
        await conn.execute("UPDATE public.leave_balances SET pending = pending + $4 WHERE employee_id = $1 AND leave_type_id = $2 AND year = $3", principal.employee_id, body.leave_type_id, year, days)
        manager_user = await conn.fetchval("SELECT user_id FROM public.employees WHERE id = (SELECT manager_id FROM public.employees WHERE id = $1)", principal.employee_id)
        await notify(conn, "public", [manager_user], "Leave request", f"A leave request for {days} day(s) is waiting.", "leave", "leave_request", row["id"])
        await write_audit(conn, principal, "leave.requested", "leave_request", row["id"], after={"days": float(days), "exception": exception}, trace_id=trace_id(request))
    return dump(await conn.fetchrow("SELECT * FROM public.leave_requests WHERE id = $1", row["id"]))


@router.post("/api/v1/leave/requests/{request_id}/cancel")
async def cancel(request_id: UUID, request: Request, conn=Depends(connection), principal: Principal = Depends(require("leave.request", "leave.approve_exception"))):
    item = await conn.fetchrow("SELECT * FROM public.leave_requests WHERE id = $1", request_id)
    if item is None:
        raise not_found("Leave request not found")
    if item["employee_id"] != principal.employee_id and not principal.has("leave.approve_exception"):
        raise forbidden()
    if item["status"] in {"rejected", "cancelled"}:
        raise bad_request("This request is already closed")
    year = item["start_date"].year
    async with conn.transaction():
        if item["status"] == "approved":
            await conn.execute("UPDATE public.leave_balances SET used = GREATEST(used - $4, 0) WHERE employee_id = $1 AND leave_type_id = $2 AND year = $3", item["employee_id"], item["leave_type_id"], year, item["days"])
        else:
            await conn.execute("UPDATE public.leave_balances SET pending = GREATEST(pending - $4, 0) WHERE employee_id = $1 AND leave_type_id = $2 AND year = $3", item["employee_id"], item["leave_type_id"], year, item["days"])
        updated = await conn.fetchrow("UPDATE public.leave_requests SET status = 'cancelled', updated_at = now() WHERE id = $1 RETURNING *", request_id)
        if item["approval_request_id"]:
            await conn.execute("UPDATE public.approval_requests SET status = 'cancelled', updated_at = now() WHERE id = $1 AND status = 'pending'", item["approval_request_id"])
        await write_audit(conn, principal, "leave.cancelled", "leave_request", request_id, trace_id=trace_id(request))
    return dump(updated)


@router.post("/api/v1/leave/requests/{request_id}/decision")
async def decide(request_id: UUID, body: DecisionBody, request: Request, conn=Depends(connection), principal: Principal = Depends(require("leave.approve", "leave.approve_exception"))):
    item = await conn.fetchrow("SELECT * FROM public.leave_requests WHERE id = $1", request_id)
    if item is None or not item["approval_request_id"]:
        raise not_found("Leave request not found")
    approval = await decide_approval(conn, item["approval_request_id"], principal, body.decision, body.notes)
    status = "approved" if approval["status"] == "approved" else "rejected" if approval["status"] == "rejected" else "pending_hr" if approval["current_step"] > 1 else "pending_manager"
    if status == "pending_hr" and not principal.has("leave.approve") and "hr" not in principal.roles:
        pass
    year = item["start_date"].year
    async with conn.transaction():
        if status == "approved":
            await conn.execute("UPDATE public.leave_balances SET pending = GREATEST(pending - $4, 0), used = used + $4 WHERE employee_id = $1 AND leave_type_id = $2 AND year = $3", item["employee_id"], item["leave_type_id"], year, item["days"])
        elif status == "rejected":
            await conn.execute("UPDATE public.leave_balances SET pending = GREATEST(pending - $4, 0) WHERE employee_id = $1 AND leave_type_id = $2 AND year = $3", item["employee_id"], item["leave_type_id"], year, item["days"])
        updated = await conn.fetchrow("UPDATE public.leave_requests SET status = $2, updated_at = now() WHERE id = $1 RETURNING *", request_id, status)
        requester = await conn.fetchval("SELECT user_id FROM public.employees WHERE id = $1", item["employee_id"])
        await notify(conn, "public", [requester], "Leave request updated", f"Your leave request is now {status}.", "leave", "leave_request", request_id)
        await write_audit(conn, principal, "leave.decided", "leave_request", request_id, after={"status": status}, trace_id=trace_id(request))
    return dump(updated)


@router.get("/api/v1/holidays")
async def holidays(conn=Depends(connection), _: Principal = Depends(require("leave.read"))):
    return [dump(row) for row in await conn.fetch("SELECT * FROM public.holidays ORDER BY holiday_date")]


@router.post("/api/v1/holidays", status_code=201)
async def create_holiday(body: HolidayBody, request: Request, conn=Depends(connection), principal: Principal = Depends(require("leave.policy.manage"))):
    row = await conn.fetchrow(
        "INSERT INTO public.holidays (name, holiday_date, location_id) VALUES ($1,$2,$3) RETURNING *",
        body.name,
        body.holiday_date,
        body.location_id,
    )
    await write_audit(conn, principal, "holiday.created", "holiday", row["id"], after=dump(row), trace_id=trace_id(request))
    return dump(row)
