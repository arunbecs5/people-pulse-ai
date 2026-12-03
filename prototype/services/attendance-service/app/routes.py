from datetime import datetime, timedelta
from uuid import UUID
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel

from peoplepulse_auth.principal import Principal
from peoplepulse_authz.deps import require
from peoplepulse_authz.scope import Args, employee_filter
from peoplepulse_common.audit import write_audit
from peoplepulse_common.db import connection, trace_id
from peoplepulse_common.errors import bad_request, forbidden, not_found
from peoplepulse_common.serializers import dump
from peoplepulse_common.workflow import decide_approval, open_approval
from peoplepulse_messaging.outbox import notify

router = APIRouter()


class PunchBody(BaseModel):
    employee_code: str | None = None
    note: str | None = None


class ImportPunch(BaseModel):
    employee_code: str
    punched_at: datetime
    direction: str
    external_id: str
    source: str = "biometric"


class ImportBody(BaseModel):
    punches: list[ImportPunch]


class RegularizationBody(BaseModel):
    work_date: str
    requested_check_in: datetime | None = None
    requested_check_out: datetime | None = None
    reason: str


class DecisionBody(BaseModel):
    decision: str
    notes: str | None = None


class ShiftBody(BaseModel):
    name: str
    start_time: str
    end_time: str
    grace_minutes: int = 15


def _now(request: Request) -> datetime:
    return datetime.now(ZoneInfo(request.app.state.settings.timezone))


async def _visible_employee(conn, principal: Principal, employee_id: UUID) -> None:
    if principal.employee_id == employee_id:
        return
    args = Args()
    clause = employee_filter(principal, args)
    allowed = await conn.fetchval(f"SELECT 1 FROM public.employees e WHERE e.id = {args.add(employee_id)} AND {clause}", *args.values)
    if not allowed:
        raise forbidden()


@router.get("/api/v1/attendance/stats")
async def stats(conn=Depends(connection), principal: Principal = Depends(require("attendance.read", "attendance.read_team"))):
    args = Args()
    clause = employee_filter(principal, args, "e")
    today = args.add(datetime.now(ZoneInfo("Asia/Kolkata")).date())
    row = await conn.fetchrow(
        f"""
        SELECT count(*) FILTER (WHERE a.status IN ('present','late')) AS present,
               count(*) FILTER (WHERE a.status = 'late') AS late,
               count(*) FILTER (WHERE a.status = 'missing_punch') AS missing
        FROM public.attendance_records a
        JOIN public.employees e ON e.id = a.employee_id
        WHERE a.work_date = {today} AND {clause}
        """,
        *args.values,
    )
    return dump(row)


@router.get("/api/v1/attendance")
async def listing(date_from: str | None = None, date_to: str | None = None, conn=Depends(connection), principal: Principal = Depends(require("attendance.read", "attendance.read_team"))):
    args = Args()
    filters = [employee_filter(principal, args, "e")]
    if date_from:
        filters.append(f"a.work_date >= {args.add(date_from)}")
    if date_to:
        filters.append(f"a.work_date <= {args.add(date_to)}")
    rows = await conn.fetch(
        f"""
        SELECT a.*, e.first_name, e.last_name, e.employee_code
        FROM public.attendance_records a
        JOIN public.employees e ON e.id = a.employee_id
        WHERE {' AND '.join(filters)}
        ORDER BY a.work_date DESC, e.first_name
        LIMIT 200
        """,
        *args.values,
    )
    return [dump(row) for row in rows]


@router.get("/api/v1/attendance/anomalies")
async def anomalies(conn=Depends(connection), principal: Principal = Depends(require("attendance.read", "attendance.read_team"))):
    args = Args()
    clause = employee_filter(principal, args, "e")
    rows = await conn.fetch(
        f"""
        SELECT a.*, e.first_name, e.last_name, e.employee_code
        FROM public.attendance_records a
        JOIN public.employees e ON e.id = a.employee_id
        WHERE a.status IN ('missing_punch','absent','late') AND {clause}
        ORDER BY a.work_date DESC LIMIT 100
        """,
        *args.values,
    )
    return [dump(row) for row in rows]


@router.post("/api/v1/attendance/check-in")
async def check_in(body: PunchBody, request: Request, conn=Depends(connection), principal: Principal = Depends(require("attendance.checkin", "attendance.manage"))):
    employee_id = principal.employee_id
    if body.employee_code:
        if not principal.has("attendance.manage"):
            raise forbidden("You can check in only for yourself")
        employee_id = await conn.fetchval("SELECT id FROM public.employees WHERE employee_code = $1", body.employee_code)
    if employee_id is None:
        raise not_found("Employee not found")
    now = _now(request)
    shift = await conn.fetchrow("SELECT * FROM public.shifts WHERE is_default = true LIMIT 1")
    status = "present"
    if shift:
        grace = datetime.combine(now.date(), shift["start_time"], now.tzinfo) + timedelta(minutes=shift["grace_minutes"])
        if now > grace:
            status = "late"
    row = await conn.fetchrow(
        """
        INSERT INTO public.attendance_records (employee_id, work_date, shift_id, check_in, source, status)
        VALUES ($1,$2,$3,$4,'manual',$5)
        ON CONFLICT (employee_id, work_date) DO UPDATE SET check_in = COALESCE(public.attendance_records.check_in, EXCLUDED.check_in), status = EXCLUDED.status
        RETURNING *
        """,
        employee_id,
        now.date(),
        shift["id"] if shift else None,
        now,
        status,
    )
    await conn.execute(
        "INSERT INTO public.attendance_punches (employee_id, punched_at, direction, source) VALUES ($1,$2,'in','manual')",
        employee_id,
        now,
    )
    await write_audit(conn, principal, "attendance.check_in", "attendance", row["id"], after=dump(row), trace_id=trace_id(request))
    return dump(row)


@router.post("/api/v1/attendance/check-out")
async def check_out(request: Request, conn=Depends(connection), principal: Principal = Depends(require("attendance.checkin"))):
    if principal.employee_id is None:
        raise not_found("No employee profile is linked to this user")
    now = _now(request)
    row = await conn.fetchrow(
        "SELECT * FROM public.attendance_records WHERE employee_id = $1 AND work_date = $2",
        principal.employee_id,
        now.date(),
    )
    if row is None or row["check_in"] is None:
        raise bad_request("Check in before checking out")
    minutes = int((now - row["check_in"]).total_seconds() // 60)
    updated = await conn.fetchrow(
        "UPDATE public.attendance_records SET check_out = $2, worked_minutes = $3 WHERE id = $1 RETURNING *",
        row["id"],
        now,
        max(minutes, 0),
    )
    await conn.execute(
        "INSERT INTO public.attendance_punches (employee_id, punched_at, direction, source) VALUES ($1,$2,'out','manual')",
        principal.employee_id,
        now,
    )
    await write_audit(conn, principal, "attendance.check_out", "attendance", row["id"], after=dump(updated), trace_id=trace_id(request))
    return dump(updated)


@router.post("/api/v1/attendance/import")
async def import_punches(body: ImportBody, request: Request, conn=Depends(connection), principal: Principal = Depends(require("attendance.import"))):
    accepted = 0
    duplicates = 0
    async with conn.transaction():
        for punch in body.punches:
            if punch.direction not in {"in", "out"} or punch.source not in {"biometric", "system", "manual"}:
                raise bad_request("Punch direction or source is invalid")
            employee_id = await conn.fetchval("SELECT id FROM public.employees WHERE employee_code = $1", punch.employee_code)
            if employee_id is None:
                raise not_found(f"Employee {punch.employee_code} was not found")
            inserted = await conn.fetchval(
                """
                INSERT INTO public.attendance_punches (employee_id, punched_at, direction, source, external_id)
                VALUES ($1,$2,$3,$4,$5)
                ON CONFLICT (source, external_id) WHERE external_id IS NOT NULL DO NOTHING
                RETURNING id
                """,
                employee_id,
                punch.punched_at,
                punch.direction,
                punch.source,
                punch.external_id,
            )
            if inserted is None:
                duplicates += 1
                continue
            accepted += 1
            work_date = punch.punched_at.date()
            record = await conn.fetchrow("SELECT * FROM public.attendance_records WHERE employee_id = $1 AND work_date = $2", employee_id, work_date)
            if record is None:
                await conn.execute(
                    "INSERT INTO public.attendance_records (employee_id, work_date, check_in, check_out, source, status) VALUES ($1,$2,$3,$4,$5,'present')",
                    employee_id,
                    work_date,
                    punch.punched_at if punch.direction == "in" else None,
                    punch.punched_at if punch.direction == "out" else None,
                    punch.source,
                )
            elif punch.direction == "in":
                await conn.execute("UPDATE public.attendance_records SET check_in = COALESCE(check_in, $2), source = $3 WHERE id = $1", record["id"], punch.punched_at, punch.source)
            else:
                await conn.execute("UPDATE public.attendance_records SET check_out = $2, source = $3 WHERE id = $1", record["id"], punch.punched_at, punch.source)
        await write_audit(conn, principal, "attendance.imported", "attendance_punch", None, after={"accepted": accepted, "duplicates": duplicates}, trace_id=trace_id(request))
    return {"accepted": accepted, "duplicates": duplicates}


@router.get("/api/v1/shifts")
async def shifts(conn=Depends(connection), _: Principal = Depends(require("attendance.read", "attendance.manage"))):
    return [dump(row) for row in await conn.fetch("SELECT * FROM public.shifts ORDER BY name")]


@router.post("/api/v1/shifts", status_code=201)
async def create_shift(body: ShiftBody, request: Request, conn=Depends(connection), principal: Principal = Depends(require("attendance.policy.manage", "attendance.manage"))):
    row = await conn.fetchrow(
        "INSERT INTO public.shifts (name, start_time, end_time, grace_minutes) VALUES ($1,$2::time,$3::time,$4) RETURNING *",
        body.name,
        body.start_time,
        body.end_time,
        body.grace_minutes,
    )
    await write_audit(conn, principal, "shift.created", "shift", row["id"], after=dump(row), trace_id=trace_id(request))
    return dump(row)


@router.get("/api/v1/attendance/regularizations")
async def regularizations(conn=Depends(connection), principal: Principal = Depends(require("attendance.read", "attendance.read_team", "attendance.approve"))):
    args = Args()
    clause = employee_filter(principal, args, "e")
    rows = await conn.fetch(
        f"""
        SELECT r.*, e.first_name, e.last_name, e.employee_code
        FROM public.attendance_regularizations r
        JOIN public.employees e ON e.id = r.employee_id
        WHERE {clause}
        ORDER BY r.created_at DESC LIMIT 100
        """,
        *args.values,
    )
    return [dump(row) for row in rows]


@router.post("/api/v1/attendance/regularizations", status_code=201)
async def request_regularization(body: RegularizationBody, request: Request, conn=Depends(connection), principal: Principal = Depends(require("attendance.checkin"))):
    if principal.employee_id is None:
        raise not_found("No employee profile is linked to this user")
    async with conn.transaction():
        row = await conn.fetchrow(
            """
            INSERT INTO public.attendance_regularizations (employee_id, work_date, requested_check_in, requested_check_out, reason)
            VALUES ($1,$2,$3,$4,$5) RETURNING *
            """,
            principal.employee_id,
            body.work_date,
            body.requested_check_in,
            body.requested_check_out,
            body.reason,
        )
        approval = await open_approval(
            conn,
            workflow_code="attendance_regularization",
            module="attendance",
            entity_type="attendance_regularization",
            entity_id=row["id"],
            requester_id=principal.user_id,
            requester_employee_id=principal.employee_id,
            payload={"exception": False, "work_date": body.work_date},
        )
        await conn.execute("UPDATE public.attendance_regularizations SET approval_request_id = $2 WHERE id = $1", row["id"], approval["id"])
        manager_user = await conn.fetchval("SELECT user_id FROM public.employees WHERE id = (SELECT manager_id FROM public.employees WHERE id = $1)", principal.employee_id)
        await notify(conn, "public", [manager_user], "Attendance correction", f"A regularization request was submitted for {body.work_date}.", "attendance", "attendance_regularization", row["id"])
        await write_audit(conn, principal, "attendance.regularization_requested", "attendance_regularization", row["id"], after=dump(row), trace_id=trace_id(request))
    return dump(await conn.fetchrow("SELECT * FROM public.attendance_regularizations WHERE id = $1", row["id"]))


@router.post("/api/v1/attendance/regularizations/{item_id}/decision")
async def decide(item_id: UUID, body: DecisionBody, request: Request, conn=Depends(connection), principal: Principal = Depends(require("attendance.approve", "leave.approve_exception"))):
    item = await conn.fetchrow("SELECT * FROM public.attendance_regularizations WHERE id = $1", item_id)
    if item is None or item["approval_request_id"] is None:
        raise not_found("Regularization not found")
    if body.decision == "approve" and "attendance.approve" not in principal.permissions and "hr" not in principal.roles and "super_admin" not in principal.roles:
        raise forbidden()
    approval = await decide_approval(conn, item["approval_request_id"], principal, body.decision, body.notes)
    status = "approved" if approval["status"] == "approved" else "rejected" if approval["status"] == "rejected" else "pending_hr" if approval["current_step"] > 1 else "pending_manager"
    updated = await conn.fetchrow("UPDATE public.attendance_regularizations SET status = $2, updated_at = now() WHERE id = $1 RETURNING *", item_id, status)
    if status == "approved":
        await conn.execute(
            """
            INSERT INTO public.attendance_records (employee_id, work_date, check_in, check_out, source, status)
            VALUES ($1,$2,$3,$4,'manual','present')
            ON CONFLICT (employee_id, work_date) DO UPDATE SET check_in = EXCLUDED.check_in, check_out = EXCLUDED.check_out, status = 'present'
            """,
            item["employee_id"],
            item["work_date"],
            item["requested_check_in"],
            item["requested_check_out"],
        )
    requester = await conn.fetchval("SELECT user_id FROM public.employees WHERE id = $1", item["employee_id"])
    await notify(conn, "public", [requester], "Attendance correction updated", f"The request is now {status}.", "attendance", "attendance_regularization", item_id)
    await write_audit(conn, principal, "attendance.regularization_decided", "attendance_regularization", item_id, after={"status": status, "notes": body.notes}, trace_id=trace_id(request))
    return dump(updated)
