from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field

from peoplepulse_auth.principal import Principal
from peoplepulse_authz.deps import require
from peoplepulse_common.audit import write_audit
from peoplepulse_common.db import connection, trace_id
from peoplepulse_common.errors import bad_request, forbidden, not_found
from peoplepulse_common.serializers import dump
from peoplepulse_messaging.outbox import notify

router = APIRouter()


class WorkflowBody(BaseModel):
    name: str
    job_family: str | None = None
    description: str | None = None
    stages: list[dict] = Field(default_factory=list)


class ScheduleBody(BaseModel):
    application_id: UUID
    stage_id: UUID | None = None
    round_name: str
    scheduled_start: datetime
    scheduled_end: datetime
    meeting_link: str | None = None
    interviewer_ids: list[UUID] = Field(default_factory=list)


class FeedbackBody(BaseModel):
    overall_rating: float | None = None
    recommendation: str | None = None
    comments: str | None = None
    criteria: list[dict] = Field(default_factory=list)


class DecisionBody(BaseModel):
    decision: str


def _can_read_all(principal: Principal) -> bool:
    return principal.has("interview.read") and principal.scope_type == "organization"


def _can_schedule(principal: Principal) -> bool:
    return principal.has("interview.schedule")


async def _assigned(conn, interview_id, employee_id) -> bool:
    if employee_id is None:
        return False
    return bool(await conn.fetchval("SELECT 1 FROM recruitment.interview_panel WHERE interview_id = $1 AND employee_id = $2", interview_id, employee_id))


def _interview_select() -> str:
    return """
        SELECT i.*, c.full_name AS candidate_name, c.id AS candidate_id, j.title AS job_title, j.id AS job_id,
               s.name AS stage_name, s.scorecard_criteria, s.interviewer_role,
               mine.id AS my_feedback_id, mine.overall_rating AS my_rating, mine.recommendation AS my_recommendation, mine.submitted_at AS my_submitted_at
        FROM recruitment.interviews i
        JOIN recruitment.candidate_applications a ON a.id = i.application_id
        JOIN recruitment.candidates c ON c.id = a.candidate_id
        JOIN recruitment.job_requisitions j ON j.id = a.job_id
        LEFT JOIN recruitment.interview_stages s ON s.id = i.stage_id
        LEFT JOIN LATERAL (
            SELECT id, overall_rating, recommendation, submitted_at
            FROM recruitment.interview_feedback
            WHERE interview_id = i.id AND interviewer_id = $1
        ) mine ON true
    """


@router.get("/api/v1/interview-workflows")
async def workflows(conn=Depends(connection), _: Principal = Depends(require("interview.read", "interview.schedule", "recruitment.job.read"))):
    rows = await conn.fetch("SELECT * FROM recruitment.interview_workflows ORDER BY name")
    result = []
    for row in rows:
        item = dump(row)
        item["stages"] = [dump(stage) for stage in await conn.fetch("SELECT * FROM recruitment.interview_stages WHERE workflow_id = $1 ORDER BY stage_order", row["id"])]
        result.append(item)
    return result


@router.post("/api/v1/interview-workflows", status_code=201)
async def create_workflow(body: WorkflowBody, request: Request, conn=Depends(connection), principal: Principal = Depends(require("recruitment.job.update", "interview.schedule"))):
    async with conn.transaction():
        row = await conn.fetchrow(
            "INSERT INTO recruitment.interview_workflows (name, job_family, description, created_by) VALUES ($1,$2,$3,$4) RETURNING *",
            body.name,
            body.job_family,
            body.description,
            principal.user_id,
        )
        for index, stage in enumerate(body.stages, start=1):
            await conn.execute(
                """
                INSERT INTO recruitment.interview_stages (workflow_id, stage_order, name, interviewer_role, mandatory, duration_minutes, scorecard_criteria)
                VALUES ($1,$2,$3,$4,$5,$6,$7)
                """,
                row["id"],
                stage.get("stage_order", index),
                stage.get("name") or f"Round {index}",
                stage.get("interviewer_role"),
                stage.get("mandatory", True),
                stage.get("duration_minutes", 60),
                stage.get("scorecard_criteria") or [],
            )
        await write_audit(conn, principal, "interview_workflow.created", "interview_workflow", row["id"], after={"name": body.name}, trace_id=trace_id(request))
    return {"id": str(row["id"])}


@router.get("/api/v1/interviews")
async def interviews(conn=Depends(connection), principal: Principal = Depends(require("interview.read", "interview.feedback", "interview.schedule"))):
    sql = _interview_select()
    if _can_read_all(principal) or _can_schedule(principal):
        rows = await conn.fetch(sql + " ORDER BY i.scheduled_start DESC LIMIT 200", principal.employee_id)
    else:
        rows = await conn.fetch(
            sql + " JOIN recruitment.interview_panel p ON p.interview_id = i.id WHERE p.employee_id = $1 ORDER BY i.scheduled_start DESC",
            principal.employee_id,
        )
    return [dump(row) for row in rows]


@router.get("/api/v1/interviews/{interview_id}")
async def get_interview(interview_id: UUID, conn=Depends(connection), principal: Principal = Depends(require("interview.read", "interview.feedback", "interview.schedule"))):
    row = await conn.fetchrow(_interview_select() + " WHERE i.id = $2", principal.employee_id, interview_id)
    if row is None:
        raise not_found("Interview not found")
    if not (_can_read_all(principal) or _can_schedule(principal) or await _assigned(conn, interview_id, principal.employee_id)):
        raise forbidden()
    item = dump(row)
    item["panel"] = [dump(member) for member in await conn.fetch(
        "SELECT p.employee_id, p.panel_role, e.first_name, e.last_name FROM recruitment.interview_panel p JOIN public.employees e ON e.id = p.employee_id WHERE p.interview_id = $1",
        interview_id,
    )]
    item["feedback"] = [dump(entry) for entry in await conn.fetch(
        "SELECT f.*, e.first_name, e.last_name FROM recruitment.interview_feedback f JOIN public.employees e ON e.id = f.interviewer_id WHERE f.interview_id = $1 ORDER BY f.submitted_at",
        interview_id,
    )]
    item["scorecards"] = [dump(card) for card in await conn.fetch("SELECT * FROM recruitment.interview_scorecards WHERE interview_id = $1", interview_id)]
    item["scorecard_criteria"] = row["scorecard_criteria"] or [{"name": "Technical competency", "scale": 5}, {"name": "Communication", "scale": 5}]
    item["can_submit"] = bool(principal.employee_id) and (_can_schedule(principal) or await _assigned(conn, interview_id, principal.employee_id) or "super_admin" in principal.roles)
    return item


@router.post("/api/v1/interviews", status_code=201)
async def schedule(body: ScheduleBody, request: Request, conn=Depends(connection), principal: Principal = Depends(require("interview.schedule"))):
    if body.scheduled_end <= body.scheduled_start:
        raise bad_request("Interview end must be after the start")
    async with conn.transaction():
        row = await conn.fetchrow(
            """
            INSERT INTO recruitment.interviews (application_id, stage_id, round_name, scheduled_start, scheduled_end, meeting_link, created_by)
            VALUES ($1,$2,$3,$4,$5,$6,$7) RETURNING *
            """,
            body.application_id,
            body.stage_id,
            body.round_name,
            body.scheduled_start,
            body.scheduled_end,
            body.meeting_link,
            principal.user_id,
        )
        user_ids = []
        for employee_id in body.interviewer_ids:
            await conn.execute("INSERT INTO recruitment.interview_panel (interview_id, employee_id) VALUES ($1,$2) ON CONFLICT DO NOTHING", row["id"], employee_id)
            user_id = await conn.fetchval("SELECT user_id FROM public.employees WHERE id = $1", employee_id)
            if user_id:
                user_ids.append(user_id)
        await notify(conn, "recruitment", user_ids, "Interview scheduled", f"{body.round_name} is scheduled.", "interview", "interview", row["id"])
        await write_audit(conn, principal, "interview.scheduled", "interview", row["id"], after=dump(row), trace_id=trace_id(request))
    return dump(row)


@router.post("/api/v1/interviews/{interview_id}/cancel")
async def cancel(interview_id: UUID, request: Request, conn=Depends(connection), principal: Principal = Depends(require("interview.schedule"))):
    row = await conn.fetchrow("UPDATE recruitment.interviews SET status = 'cancelled' WHERE id = $1 RETURNING *", interview_id)
    if row is None:
        raise not_found("Interview not found")
    await write_audit(conn, principal, "interview.cancelled", "interview", interview_id, trace_id=trace_id(request))
    return dump(row)


@router.post("/api/v1/interviews/{interview_id}/feedback")
async def feedback(interview_id: UUID, body: FeedbackBody, request: Request, conn=Depends(connection), principal: Principal = Depends(require("interview.feedback"))):
    if principal.employee_id is None:
        raise forbidden("An interviewer or recruiter employee profile is required")
    interview = await conn.fetchrow("SELECT id FROM recruitment.interviews WHERE id = $1", interview_id)
    if interview is None:
        raise not_found("Interview not found")
    assigned = await _assigned(conn, interview_id, principal.employee_id)
    if not assigned and not _can_schedule(principal) and "super_admin" not in principal.roles:
        raise forbidden("Only assigned interviewers or recruiters can submit feedback")
    if body.recommendation and body.recommendation not in {"strong_yes", "yes", "neutral", "no", "strong_no"}:
        raise bad_request("Unknown recommendation")
    async with conn.transaction():
        row = await conn.fetchrow(
            """
            INSERT INTO recruitment.interview_feedback (interview_id, interviewer_id, overall_rating, recommendation, comments)
            VALUES ($1,$2,$3,$4,$5)
            ON CONFLICT (interview_id, interviewer_id) DO UPDATE SET overall_rating = EXCLUDED.overall_rating, recommendation = EXCLUDED.recommendation, comments = EXCLUDED.comments, submitted_at = now()
            RETURNING *
            """,
            interview_id,
            principal.employee_id,
            body.overall_rating,
            body.recommendation,
            body.comments,
        )
        await conn.execute(
            """
            INSERT INTO recruitment.interview_scorecards (interview_id, interviewer_id, criteria)
            VALUES ($1,$2,$3)
            ON CONFLICT (interview_id, interviewer_id) DO UPDATE SET criteria = EXCLUDED.criteria, submitted_at = now()
            """,
            interview_id,
            principal.employee_id,
            body.criteria,
        )
        panel_role = "recruiter" if _can_schedule(principal) else "interviewer"
        await conn.execute(
            "INSERT INTO recruitment.interview_panel (interview_id, employee_id, panel_role) VALUES ($1,$2,$3) ON CONFLICT DO NOTHING",
            interview_id,
            principal.employee_id,
            panel_role,
        )
        await write_audit(conn, principal, "interview.feedback_submitted", "interview", interview_id, after={"recommendation": body.recommendation}, trace_id=trace_id(request))
    return dump(row)


@router.get("/api/v1/interviews/{interview_id}/feedback")
async def list_feedback(interview_id: UUID, conn=Depends(connection), principal: Principal = Depends(require("interview.read", "interview.feedback", "interview.decide"))):
    if not _can_read_all(principal) and not principal.has("interview.decide"):
        assigned = await conn.fetchval("SELECT 1 FROM recruitment.interview_panel WHERE interview_id = $1 AND employee_id = $2", interview_id, principal.employee_id)
        if not assigned:
            raise forbidden()
    feedback_rows = [dump(row) for row in await conn.fetch("SELECT f.*, e.first_name, e.last_name FROM recruitment.interview_feedback f JOIN public.employees e ON e.id = f.interviewer_id WHERE f.interview_id = $1", interview_id)]
    panel = [dump(row) for row in await conn.fetch("SELECT p.employee_id, e.first_name, e.last_name FROM recruitment.interview_panel p JOIN public.employees e ON e.id = p.employee_id WHERE p.interview_id = $1", interview_id)]
    submitted = {item["interviewer_id"] for item in feedback_rows}
    missing = [member for member in panel if member["employee_id"] not in submitted]
    return {"feedback": feedback_rows, "missing": missing, "scorecards": [dump(row) for row in await conn.fetch("SELECT * FROM recruitment.interview_scorecards WHERE interview_id = $1", interview_id)]}


@router.post("/api/v1/interviews/{interview_id}/decision")
async def decision(interview_id: UUID, body: DecisionBody, request: Request, conn=Depends(connection), principal: Principal = Depends(require("interview.decide"))):
    if body.decision not in {"advance", "hold", "reject", "pending"}:
        raise bad_request("Decision must be advance, hold, reject, or pending")
    row = await conn.fetchrow("UPDATE recruitment.interviews SET decision = $2, status = 'completed' WHERE id = $1 RETURNING *", interview_id, body.decision)
    if row is None:
        raise not_found("Interview not found")
    await write_audit(conn, principal, "interview.decision_recorded", "interview", interview_id, after={"decision": body.decision, "decided_by": "human"}, trace_id=trace_id(request))
    return dump(row)


@router.post("/api/v1/interviews/question-suggestions")
async def questions(request: Request, principal: Principal = Depends(require("interview.schedule", "interview.feedback"))):
    body = await request.json()
    title = body.get("title") or "the role"
    skills = body.get("skills") or []
    suggestions = [
        f"Describe a recent problem you solved using {skill}." for skill in skills[:4]
    ] or [f"Walk through a recent project that matches {title}."]
    suggestions.append("Tell us about a disagreement with a teammate and how you resolved it.")
    return {"source": "template", "llm_used": False, "questions": suggestions, "note": "These are starter questions for a human interviewer. PeoplePulse does not conduct interviews."}
