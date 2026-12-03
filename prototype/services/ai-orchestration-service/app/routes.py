from uuid import UUID

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field

from app.engine import confirm, execute
from peoplepulse_ai.provider import provider_status
from peoplepulse_auth.principal import Principal
from peoplepulse_authz.deps import get_principal, require
from peoplepulse_common.audit import write_audit
from peoplepulse_common.db import connection, trace_id
from peoplepulse_common.errors import bad_request, not_found
from peoplepulse_common.serializers import dump

router = APIRouter()


class ExecuteBody(BaseModel):
    message: str = Field(min_length=1, max_length=4000)
    agent_code: str | None = None
    model_name: str | None = None


class ConfirmBody(BaseModel):
    approval_id: UUID


class AgentUpdate(BaseModel):
    enabled: bool | None = None
    model_name: str | None = None
    temperature: float | None = None
    system_prompt: str | None = None
    tool_allowlist: list[str] | None = None
    allowed_roles: list[str] | None = None
    max_steps: int | None = None
    timeout_seconds: int | None = None
    rate_limit_per_hour: int | None = None
    approval_policy: str | None = None


class RollbackBody(BaseModel):
    version_no: int


@router.get("/api/v1/ai/provider")
async def provider(request: Request, _: Principal = Depends(require("ai.agent.read", "ai.agent.execute", "ai.agent.manage"))):
    return await provider_status(request.app.state.settings)


@router.get("/api/v1/agents")
async def agents(conn=Depends(connection), _: Principal = Depends(require("ai.agent.read", "ai.agent.manage", "ai.agent.execute"))):
    rows = await conn.fetch("SELECT id, code, name, description, agent_type, enabled, provider, model_name, temperature, prompt_version, tool_allowlist, allowed_roles, approval_policy, max_steps, timeout_seconds, rate_limit_per_hour, version, deployment_status FROM ai.agent_registry ORDER BY name")
    return [dump(row) for row in rows]


@router.get("/api/v1/agents/{code}")
async def agent_detail(code: str, conn=Depends(connection), _: Principal = Depends(require("ai.agent.read", "ai.agent.manage"))):
    row = await conn.fetchrow("SELECT * FROM ai.agent_registry WHERE code = $1", code)
    if row is None:
        raise not_found("Agent not found")
    item = dump(row)
    item["prompts"] = [dump(prompt) for prompt in await conn.fetch("SELECT id, version_no, notes, created_at, system_prompt FROM ai.agent_prompt_versions WHERE agent_id = $1 ORDER BY version_no DESC", row["id"])]
    return item


@router.patch("/api/v1/agents/{code}")
async def update_agent(code: str, body: AgentUpdate, request: Request, conn=Depends(connection), principal: Principal = Depends(require("ai.agent.manage"))):
    current = await conn.fetchrow("SELECT * FROM ai.agent_registry WHERE code = $1", code)
    if current is None:
        raise not_found("Agent not found")
    if body.approval_policy and body.approval_policy not in {"always", "writes", "never"}:
        raise bad_request("Unknown approval policy")
    async with conn.transaction():
        row = await conn.fetchrow(
            """
            UPDATE ai.agent_registry SET
                enabled = COALESCE($2, enabled), model_name = COALESCE($3, model_name), temperature = COALESCE($4, temperature),
                system_prompt = COALESCE($5, system_prompt), tool_allowlist = COALESCE($6, tool_allowlist), allowed_roles = COALESCE($7, allowed_roles),
                max_steps = COALESCE($8, max_steps), timeout_seconds = COALESCE($9, timeout_seconds), rate_limit_per_hour = COALESCE($10, rate_limit_per_hour),
                approval_policy = COALESCE($11, approval_policy), version = version + 1, updated_at = now(),
                prompt_version = CASE WHEN $5::text IS NULL THEN prompt_version ELSE prompt_version + 1 END
            WHERE code = $1 RETURNING *
            """,
            code,
            body.enabled,
            body.model_name,
            body.temperature,
            body.system_prompt,
            body.tool_allowlist,
            body.allowed_roles,
            body.max_steps,
            body.timeout_seconds,
            body.rate_limit_per_hour,
            body.approval_policy,
        )
        if body.system_prompt:
            await conn.execute(
                "INSERT INTO ai.agent_prompt_versions (agent_id, version_no, system_prompt, created_by, notes) VALUES ($1,$2,$3,$4,'Updated from agent configuration')",
                row["id"],
                row["prompt_version"],
                body.system_prompt,
                principal.user_id,
            )
        await write_audit(conn, principal, "agent.updated", "agent", row["id"], before={"enabled": current["enabled"], "prompt_version": current["prompt_version"]}, after={"enabled": row["enabled"], "prompt_version": row["prompt_version"]}, trace_id=trace_id(request))
    return dump(row)


@router.post("/api/v1/agents/{code}/rollback")
async def rollback(code: str, body: RollbackBody, request: Request, conn=Depends(connection), principal: Principal = Depends(require("ai.agent.manage"))):
    agent = await conn.fetchrow("SELECT * FROM ai.agent_registry WHERE code = $1", code)
    if agent is None:
        raise not_found("Agent not found")
    prompt = await conn.fetchrow("SELECT * FROM ai.agent_prompt_versions WHERE agent_id = $1 AND version_no = $2", agent["id"], body.version_no)
    if prompt is None:
        raise not_found("Prompt version not found")
    next_version = agent["prompt_version"] + 1
    async with conn.transaction():
        await conn.execute("UPDATE ai.agent_registry SET system_prompt = $2, prompt_version = $3, version = version + 1, updated_at = now() WHERE id = $1", agent["id"], prompt["system_prompt"], next_version)
        await conn.execute(
            "INSERT INTO ai.agent_prompt_versions (agent_id, version_no, system_prompt, created_by, notes) VALUES ($1,$2,$3,$4,$5)",
            agent["id"],
            next_version,
            prompt["system_prompt"],
            principal.user_id,
            f"Rollback of version {body.version_no}",
        )
        await write_audit(conn, principal, "agent.prompt_rolled_back", "agent", agent["id"], after={"version": next_version}, trace_id=trace_id(request))
    return {"prompt_version": next_version}


@router.post("/api/v1/agents/execute")
async def run(body: ExecuteBody, request: Request, conn=Depends(connection), principal: Principal = Depends(require("ai.agent.execute"))):
    token = request.headers.get("authorization", "").removeprefix("Bearer ").strip()
    return await execute(conn, principal, request.app.state.settings, body.message, body.agent_code, trace_id(request) or "", token, body.model_name)


@router.post("/api/v1/agents/confirm")
async def confirm_plan(body: ConfirmBody, request: Request, conn=Depends(connection), principal: Principal = Depends(require("ai.agent.execute"))):
    token = request.headers.get("authorization", "").removeprefix("Bearer ").strip()
    result = await confirm(conn, principal, request.app.state.settings, body.approval_id, trace_id(request) or "", token)
    await write_audit(conn, principal, "agent.plan_confirmed", "agent_approval", body.approval_id, after={"status": "confirmed"}, trace_id=trace_id(request))
    return result


@router.get("/api/v1/agent-runs")
async def runs(conn=Depends(connection), principal: Principal = Depends(require("ai.run.read", "ai.agent.manage"))):
    rows = await conn.fetch(
        """
        SELECT id, agent_code, agent_version, prompt_version, user_id, trace_id, status, provider, model_name, started_at, duration_ms, error, token_usage, approval_id, request_text
        FROM ai.agent_execution_runs ORDER BY started_at DESC LIMIT 100
        """
    )
    return [dump(row) for row in rows]


@router.get("/api/v1/agent-runs/{run_id}")
async def run_detail(run_id: UUID, conn=Depends(connection), _: Principal = Depends(require("ai.run.read", "ai.agent.manage"))):
    row = await conn.fetchrow("SELECT * FROM ai.agent_execution_runs WHERE id = $1", run_id)
    if row is None:
        raise not_found("Run not found")
    item = dump(row)
    item["tools"] = [dump(tool) for tool in await conn.fetch("SELECT * FROM ai.agent_tool_execution_logs WHERE run_id = $1 ORDER BY started_at", run_id)]
    return item
