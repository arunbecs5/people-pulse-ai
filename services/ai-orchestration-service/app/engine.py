import asyncio
import time
from uuid import UUID

import httpx

from peoplepulse_ai.agents import (
    REPLY_MARKDOWN_STYLE,
    compose_reply_text,
    extract_skill,
    format_tool_output,
    normalize_llm_reply,
    resolve_agent_code,
    select_tools,
    skip_llm_narration,
)
from peoplepulse_ai.plans import interview_plan, leave_plan, regularization_plan, wants_interview_schedule, wants_leave_write, wants_regularization
from peoplepulse_ai.provider import complete_text, provider_snapshot
from peoplepulse_common.errors import AppError, bad_request, forbidden, not_found
from peoplepulse_sdk.contracts import ActionPlan


async def _call(ctx, method: str, path: str, body: dict | None = None, timeout: float = 20):
    headers = {"Authorization": f"Bearer {ctx['token']}", "X-Request-ID": ctx["trace_id"], "X-PeoplePulse-Request": "1"}
    kwargs: dict = {"headers": headers}
    if method.upper() == "GET":
        if body:
            kwargs["params"] = body
    else:
        kwargs["json"] = body
    async with httpx.AsyncClient(timeout=timeout) as client:
        response = await client.request(method, ctx["gateway"].rstrip("/") + path, **kwargs)
    if response.status_code >= 400:
        message = "The domain service rejected the tool call"
        try:
            message = response.json()["error"]["message"]
        except Exception:
            message = response.text[:300] or message
        raise AppError("tool_failed", message, response.status_code)
    if not response.content:
        return {}
    return response.json()


def _allowed(principal, *codes: str) -> None:
    if not principal.has(*codes):
        raise forbidden("Your account cannot use this tool")


async def tool_employees(ctx):
    _allowed(ctx["principal"], "employee.read", "employee.read_team", "employee.read_self")
    return await _call(ctx, "GET", "/api/v1/employees", {"page_size": 10})


async def tool_attendance(ctx):
    _allowed(ctx["principal"], "attendance.read", "attendance.read_team")
    return await _call(ctx, "GET", "/api/v1/attendance/anomalies")


async def tool_leave_balances(ctx):
    _allowed(ctx["principal"], "leave.read", "leave.read_team")
    return await _call(ctx, "GET", "/api/v1/leave/balances")


async def tool_leave_policy(ctx):
    _allowed(ctx["principal"], "leave.read")
    return await _call(ctx, "GET", "/api/v1/leave/types")


async def tool_jobs(ctx):
    _allowed(ctx["principal"], "recruitment.job.read")
    return await _call(ctx, "GET", "/api/v1/jobs", {"page_size": 20})


async def tool_jd_draft(ctx):
    _allowed(ctx["principal"], "recruitment.job.read", "recruitment.job.create", "recruitment.job.update")
    return await _call(ctx, "POST", "/api/v1/jobs/descriptions/preview", {"context": ctx["message"]}, timeout=300)


async def tool_pipeline(ctx):
    _allowed(ctx["principal"], "recruitment.candidate.read")
    return await _call(ctx, "GET", "/api/v1/recruitment/pipeline")


async def tool_applications(ctx):
    _allowed(ctx["principal"], "recruitment.candidate.read")
    return await _call(ctx, "GET", "/api/v1/applications")


async def tool_interviews(ctx):
    _allowed(ctx["principal"], "interview.read", "interview.feedback")
    return await _call(ctx, "GET", "/api/v1/interviews")


async def tool_interview_questions(ctx, title: str | None = None, skills: list[str] | None = None):
    _allowed(ctx["principal"], "interview.schedule", "interview.feedback")
    return await _call(ctx, "POST", "/api/v1/interviews/question-suggestions", {"title": title or "the role", "skills": skills or []})


async def tool_interview_panel(ctx):
    _allowed(ctx["principal"], "interview.schedule", "employee.read", "employee.read_self")
    return await _call(ctx, "GET", "/api/v1/employees/lookup")


async def tool_resources(ctx, skill: str = ""):
    _allowed(ctx["principal"], "resource.read")
    params: dict = {"min_available": 20}
    if skill:
        params["skill"] = skill
    matches = await _call(ctx, "GET", "/api/v1/resources/search", params)
    if skill and not matches:
        available = await _call(ctx, "GET", "/api/v1/resources/search", {"min_available": 20})
        return {"skill": skill, "matches": [], "available": available, "note": f"Nobody currently listed with {skill} has at least 20% availability."}
    return matches


async def tool_utilization(ctx):
    _allowed(ctx["principal"], "resource.read", "resource.forecast")
    return await _call(ctx, "GET", "/api/v1/utilization/summary")


async def tool_skills(ctx):
    _allowed(ctx["principal"], "skills.read", "skills.read_team", "skills.update_self")
    return await _call(ctx, "GET", "/api/v1/skills/profiles")


async def tool_gaps(ctx):
    _allowed(ctx["principal"], "skills.read", "skills.read_team")
    return await _call(ctx, "GET", "/api/v1/skills/gaps")


async def tool_knowledge(ctx, question: str):
    _allowed(ctx["principal"], "knowledge.read")
    return await _call(ctx, "POST", "/api/v1/knowledge/query", {"question": question, "limit": 4, "use_llm": True})


async def tool_audit(ctx):
    _allowed(ctx["principal"], "audit.read")
    return await _call(ctx, "GET", "/api/v1/audit-events", {"page_size": 10})


async def tool_approvals(ctx):
    _allowed(ctx["principal"], "leave.approve", "attendance.approve", "recruitment.job.approve", "offer.approve", "resource.approve", "employee.read")
    return await _call(ctx, "GET", "/api/v1/approvals", {"status": "pending"})


TOOLS = {
    "employees.lookup": tool_employees,
    "attendance.summary": tool_attendance,
    "attendance.anomalies": tool_attendance,
    "leave.balances": tool_leave_balances,
    "leave.policy": tool_leave_policy,
    "recruitment.jobs": tool_jobs,
    "recruitment.draft_jd": tool_jd_draft,
    "recruitment.pipeline": tool_pipeline,
    "recruitment.match": tool_applications,
    "recruitment.applications": tool_applications,
    "interviews.list": tool_interviews,
    "interviews.suggest_questions": tool_interview_questions,
    "interviews.panel": tool_interview_panel,
    "resources.search": tool_resources,
    "resources.utilization": tool_utilization,
    "skills.profile": tool_skills,
    "skills.gaps": tool_gaps,
    "knowledge.search": tool_knowledge,
    "audit.recent": tool_audit,
    "approvals.inbox": tool_approvals,
}


async def invoke_tool(ctx, agent, name: str, **kwargs):
    if name not in set(agent["tool_allowlist"] or []):
        raise forbidden(f"{name} is not on this agent's allowlist")
    if name not in TOOLS:
        raise bad_request(f"{name} is not a registered tool")
    started = time.perf_counter()
    try:
        if name == "knowledge.search":
            output = await TOOLS[name](ctx, kwargs.get("question") or ctx["message"])
        elif name == "resources.search":
            output = await TOOLS[name](ctx, kwargs.get("skill") or extract_skill(ctx["message"]))
        elif name == "interviews.suggest_questions":
            output = await TOOLS[name](ctx, title=kwargs.get("title"), skills=kwargs.get("skills") or [])
        else:
            output = await TOOLS[name](ctx)
        status, error = "ok", None
    except AppError as exc:
        output, status, error = {"message": exc.message}, "error", exc.message
    ctx["logs"].append({"tool": name, "status": status, "error": error, "duration_ms": int((time.perf_counter() - started) * 1000), "output": output})
    return output


async def _narrate(settings, agent, message: str, facts: list[str], model_name: str | None, skip_llm: bool = False) -> tuple[str, dict | None, bool]:
    composed = compose_reply_text(agent, message, facts)
    if skip_llm or settings.llm_provider == "mock":
        return composed, {"source": "composed"}, False
    try:
        text, usage = await complete_text(
            settings,
            system=(agent.get("system_prompt") or "You are a PeoplePulse assistant.")
            + "\n"
            + REPLY_MARKDOWN_STYLE
            + "\nUse only the supplied facts. If facts are missing, say so in Details.",
            user=f"Question:\n{message}\n\nFacts from tools:\n" + "\n".join(f"- {line}" for line in facts),
            model=model_name or agent.get("model_name"),
            temperature=float(agent.get("temperature") or 0.2),
            num_predict=360,
        )
        cleaned = normalize_llm_reply(text, composed)
        if cleaned == composed:
            return composed, usage, False
        return cleaned, usage, True
    except AppError:
        return composed, None, False


async def build_reply(ctx, agent, settings, model_name: str | None = None) -> tuple[str, ActionPlan | None, dict | None, bool]:
    names = select_tools(agent["code"], ctx["message"], agent["tool_allowlist"] or [], TOOLS.keys())
    facts: list[str] = []
    outputs: dict = {}
    if names:
        results = await asyncio.gather(*(invoke_tool(ctx, agent, name) for name in names))
        for name, output in zip(names, results):
            outputs[name] = output
            facts.append(format_tool_output(name, output))
    if not facts:
        facts.append("No matching people, jobs, leave records, or documents were returned for that prompt.")
    plan = None
    if agent["code"] == "leave":
        plan = leave_plan(ctx["message"], outputs.get("leave.policy"))
        if wants_leave_write(ctx["message"]) and plan is None:
            facts.append("I need working dates before I can prepare a leave request. Try: apply leave tomorrow, or apply leave from 2026-12-08 to 2026-12-09.")
        elif plan:
            facts.append(plan.summary + " Confirm in the workspace. I will not call the leave service until you confirm.")
    if agent["code"] == "attendance":
        plan = regularization_plan(ctx["message"])
        if wants_regularization(ctx["message"]) and plan is None:
            facts.append("I need the work date before preparing a regularization. Try: I forgot to check in yesterday.")
        elif plan:
            facts.append(plan.summary + " Confirm in the workspace. Attendance does not change until a manager approves.")
    if agent["code"] == "interview":
        plan = interview_plan(ctx["message"], outputs.get("recruitment.applications"), outputs.get("interviews.panel"))
        if wants_interview_schedule(ctx["message"]) and plan is None:
            facts.append("I need an application to schedule against. Name the candidate or associate them with a job first. Example: schedule an interview tomorrow at 10:00 for Maya Krishnan, Technical round with Priya Sharma.")
        elif plan:
            facts.append(plan.summary + " Confirm in the workspace. I will not create the interview until you confirm.")
    if plan and not ctx["principal"].has(plan.permission):
        facts.append("You do not have permission to submit that change.")
        plan = None
    skip_llm = skip_llm_narration(agent["code"], names)
    text, usage, llm_used = await _narrate(settings, agent, ctx["message"], facts, model_name, skip_llm=skip_llm)
    return text[:4000], plan, usage, llm_used


async def execute(conn, principal, settings, message: str, agent_code: str | None, trace: str, token: str, model_name: str | None = None) -> dict:
    code, auto_routed = resolve_agent_code(message, agent_code)
    agent = await conn.fetchrow("SELECT * FROM ai.agent_registry WHERE code = $1", code)
    if agent is None:
        raise not_found("Agent not found")
    if not agent["enabled"]:
        raise bad_request(f"{agent['name']} is disabled")
    if "super_admin" not in principal.roles and not set(principal.roles).intersection(set(agent["allowed_roles"] or [])):
        raise forbidden("Your role cannot run this agent")
    if not principal.has("ai.agent.execute"):
        raise forbidden()
    recent = await conn.fetchval(
        "SELECT count(*) FROM ai.agent_execution_runs WHERE user_id = $1 AND agent_code = $2 AND started_at > now() - interval '1 hour'",
        principal.user_id,
        code,
    )
    if recent >= agent["rate_limit_per_hour"]:
        raise AppError("rate_limited", "Agent rate limit reached for this hour", 429)
    started = time.perf_counter()
    ctx = {"principal": principal, "token": token, "trace_id": trace, "gateway": settings.gateway_public_url, "message": message, "logs": []}
    error = None
    plan = None
    status = "completed"
    usage = None
    llm_used = False
    try:
        text, plan, usage, llm_used = await build_reply(ctx, agent, settings, model_name)
        if not llm_used:
            for item in ctx["logs"]:
                output = item.get("output")
                if item.get("status") == "ok" and isinstance(output, dict) and output.get("source") in {"ai", "llm", "ollama"}:
                    llm_used = True
                    usage = usage or {"source": output.get("source")}
                    break
    except AppError as exc:
        text, status, error = exc.message, "failed", exc.message
    duration = int((time.perf_counter() - started) * 1000)
    async with conn.transaction():
        run = await conn.fetchrow(
            """
            INSERT INTO ai.agent_execution_runs
            (agent_id, agent_code, agent_version, prompt_version, user_id, trace_id, request_text, status, provider, model_name, finished_at, duration_ms, error, response_text, token_usage)
            VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,now(),$11,$12,$13,$14) RETURNING *
            """,
            agent["id"],
            code,
            agent["version"],
            agent["prompt_version"],
            principal.user_id,
            trace,
            message,
            "needs_confirmation" if plan else status,
            "ollama" if llm_used else "composed",
            model_name or agent["model_name"],
            duration,
            error,
            text,
            usage,
        )
        for item in ctx["logs"]:
            await conn.execute(
                "INSERT INTO ai.agent_tool_execution_logs (run_id, tool_name, result, status, duration_ms, error) VALUES ($1,$2,$3,$4,$5,$6)",
                run["id"],
                item["tool"],
                item["output"] if isinstance(item["output"], dict) else {"value": item["output"]},
                item["status"],
                item["duration_ms"],
                item["error"],
            )
        approval_id = None
        if plan:
            approval = await conn.fetchrow(
                "INSERT INTO ai.agent_approval_requests (run_id, user_id, action_plan) VALUES ($1,$2,$3) RETURNING id",
                run["id"],
                principal.user_id,
                plan.model_dump(),
            )
            approval_id = approval["id"]
            await conn.execute("UPDATE ai.agent_execution_runs SET approval_id = $2, status = 'needs_confirmation' WHERE id = $1", run["id"], approval_id)
    provider = provider_snapshot(settings)
    payload = {
        "run_id": str(run["id"]),
        "agent": code,
        "agent_name": agent["name"],
        "agent_version": agent["version"],
        "prompt_version": agent["prompt_version"],
        "auto_routed": auto_routed,
        "status": "needs_confirmation" if plan else status,
        "text": text,
        "reply": text,
        "llm_used": llm_used,
        "provider": provider,
        "approval_id": str(approval_id) if approval_id else None,
        "plan": plan.model_dump() if plan else None,
        "tools": [{"tool": item["tool"], "status": item["status"], "duration_ms": item["duration_ms"], "error": item["error"]} for item in ctx["logs"]],
        "duration_ms": duration,
        "token_usage": usage,
    }
    for item in ctx["logs"]:
        output = item.get("output")
        if item.get("tool") == "recruitment.draft_jd" and item.get("status") == "ok" and isinstance(output, dict):
            payload["jd_draft"] = {
                "content_md": output.get("content_md"),
                "brief": output.get("brief"),
                "sections": output.get("sections"),
                "source": output.get("source"),
                "provider": output.get("provider"),
                "published": False,
                "missing": output.get("missing") or [],
            }
            break
    return payload


async def confirm(conn, principal, settings, approval_id: UUID, trace: str, token: str) -> dict:
    approval = await conn.fetchrow("SELECT * FROM ai.agent_approval_requests WHERE id = $1", approval_id)
    if approval is None or approval["user_id"] != principal.user_id:
        raise not_found("Approval request not found")
    if approval["status"] != "pending":
        raise bad_request("This plan is no longer pending")
    plan = ActionPlan.model_validate(approval["action_plan"])
    if not principal.has(plan.permission):
        raise forbidden("You no longer have permission to confirm this plan")
    if plan.method not in {"POST", "PUT", "PATCH"} or not plan.path.startswith("/api/v1/"):
        raise bad_request("The stored plan is not an allowed write")
    result = await _call({"token": token, "trace_id": trace, "gateway": settings.gateway_public_url, "principal": principal}, plan.method, plan.path, plan.body)
    await conn.execute("UPDATE ai.agent_approval_requests SET status = 'confirmed', confirmed_at = now() WHERE id = $1", approval_id)
    await conn.execute("UPDATE ai.agent_execution_runs SET status = 'completed', response_text = $2 WHERE id = $1", approval["run_id"], "Confirmed and sent to the domain service.")
    return {"status": "confirmed", "result": result}
