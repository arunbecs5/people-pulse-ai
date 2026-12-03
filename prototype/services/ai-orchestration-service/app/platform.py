from uuid import UUID

import httpx
from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field

from peoplepulse_ai.provider import complete_json, complete_text, embed_texts, provider_status
from peoplepulse_auth.principal import Principal
from peoplepulse_authz.deps import require
from peoplepulse_common.audit import write_audit
from peoplepulse_common.db import connection, trace_id
from peoplepulse_common.errors import AppError, bad_request, forbidden, not_found
from peoplepulse_common.serializers import dump

router = APIRouter()
PIPELINE_TYPES = {
    "knowledge_index",
    "dataset_prep",
    "summarization_eval",
    "embedding_eval",
    "prompt_eval",
    "fine_tune",
    "model_register",
}


class DatasetBody(BaseModel):
    name: str
    dataset_type: str
    description: str | None = None
    contains_personal_data: bool = False
    governance_approved: bool = False
    source_document_ids: list[UUID] = Field(default_factory=list)


class DatasetDecision(BaseModel):
    decision: str
    notes: str | None = None


class JobBody(BaseModel):
    pipeline_type: str
    dataset_id: UUID | None = None
    model_id: UUID | None = None


class McpInvokeBody(BaseModel):
    tool_name: str
    arguments: dict = Field(default_factory=dict)


class ModelUpdate(BaseModel):
    deployment_status: str | None = None
    approval_status: str | None = None


@router.get("/api/v1/models")
async def models(conn=Depends(connection), _: Principal = Depends(require("model.read", "training.read", "ai.agent.read", "ai.agent.execute"))):
    rows = await conn.fetch("SELECT * FROM ai.model_registry ORDER BY model_type, name")
    return [dump(row) for row in rows]


@router.post("/api/v1/models/{model_id}/test")
async def test_model(model_id: UUID, request: Request, conn=Depends(connection), principal: Principal = Depends(require("model.manage", "training.manage", "ai.agent.manage"))):
    row = await conn.fetchrow("SELECT * FROM ai.model_registry WHERE id = $1", model_id)
    if row is None:
        raise not_found("Model not found")
    status = await provider_status(request.app.state.settings)
    reachable = bool(status.get("reachable"))
    present = (row["name"] in (status.get("installed_models") or [])) if reachable else False
    health = {
        **status,
        "registry_name": row["name"],
        "model_present": present,
        "note": status.get("note") or ("Installed on Ollama." if present else "Configured, but the model is not installed locally. Pull it yourself; the app does not download models at startup."),
    }
    deployment = "available" if present else "unavailable" if status.get("provider") == "ollama" else "configured"
    updated = await conn.fetchrow(
        "UPDATE ai.model_registry SET last_health = $2, last_checked_at = now(), deployment_status = $3, updated_at = now() WHERE id = $1 RETURNING *",
        model_id,
        health,
        deployment if row["provider"] == "ollama" else row["deployment_status"],
    )
    await write_audit(conn, principal, "model.health_checked", "model", model_id, after=health, trace_id=trace_id(request))
    return dump(updated)


@router.patch("/api/v1/models/{model_id}")
async def update_model(model_id: UUID, body: ModelUpdate, request: Request, conn=Depends(connection), principal: Principal = Depends(require("model.manage"))):
    row = await conn.fetchrow(
        "UPDATE ai.model_registry SET deployment_status = COALESCE($2, deployment_status), approval_status = COALESCE($3, approval_status), updated_at = now() WHERE id = $1 RETURNING *",
        model_id,
        body.deployment_status,
        body.approval_status,
    )
    if row is None:
        raise not_found("Model not found")
    await write_audit(conn, principal, "model.updated", "model", model_id, after=dump(row), trace_id=trace_id(request))
    return dump(row)


@router.get("/api/v1/mcp/servers")
async def mcp_servers(conn=Depends(connection), _: Principal = Depends(require("mcp.read", "mcp.manage", "ai.agent.manage"))):
    rows = await conn.fetch("SELECT id, code, name, transport, base_url, secret_ref, enabled, status, allowed_tools, allowed_roles, discovered_tools, timeout_seconds, last_error, last_checked_at FROM ai.mcp_servers ORDER BY name")
    return [dump(row) for row in rows]


@router.post("/api/v1/mcp/servers/{server_id}/discover")
async def mcp_discover(server_id: UUID, request: Request, conn=Depends(connection), principal: Principal = Depends(require("mcp.manage"))):
    server = await conn.fetchrow("SELECT * FROM ai.mcp_servers WHERE id = $1", server_id)
    if server is None:
        raise not_found("MCP server not found")
    if not server["base_url"]:
        updated = await conn.fetchrow(
            "UPDATE ai.mcp_servers SET status = 'not_configured', last_error = $2, last_checked_at = now(), updated_at = now() WHERE id = $1 RETURNING *",
            server_id,
            "Set MCP base URL and secret_ref in configuration. Credentials are not stored in plaintext.",
        )
        return dump(updated)
    tools = []
    error = None
    status = "reachable"
    try:
        async with httpx.AsyncClient(timeout=server["timeout_seconds"] or 20) as client:
            response = await client.post(
                server["base_url"].rstrip("/"),
                json={"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}},
                headers=_mcp_headers(server),
            )
            response.raise_for_status()
            tools = ((response.json().get("result") or {}).get("tools")) or []
    except httpx.HTTPError as exc:
        status = "unreachable"
        error = str(exc)[:400]
    updated = await conn.fetchrow(
        "UPDATE ai.mcp_servers SET status = $2, discovered_tools = $3, last_error = $4, last_checked_at = now(), updated_at = now() WHERE id = $1 RETURNING *",
        server_id,
        status,
        tools,
        error,
    )
    await write_audit(conn, principal, "mcp.discovered", "mcp_server", server_id, after={"status": status, "tool_count": len(tools)}, trace_id=trace_id(request))
    return dump(updated)


@router.post("/api/v1/mcp/servers/{server_id}/invoke")
async def mcp_invoke(server_id: UUID, body: McpInvokeBody, request: Request, conn=Depends(connection), principal: Principal = Depends(require("mcp.invoke", "mcp.manage"))):
    server = await conn.fetchrow("SELECT * FROM ai.mcp_servers WHERE id = $1", server_id)
    if server is None:
        raise not_found("MCP server not found")
    if not server["enabled"]:
        raise forbidden("This MCP server is disabled")
    if "super_admin" not in principal.roles and not set(principal.roles).intersection(set(server["allowed_roles"] or [])):
        raise forbidden("Your role cannot invoke this MCP server")
    allowlist = set(server["allowed_tools"] or [])
    if allowlist and body.tool_name not in allowlist:
        raise forbidden("That MCP tool is not on the server allowlist")
    if not server["base_url"]:
        await conn.execute(
            "INSERT INTO ai.mcp_tool_logs (server_id, user_id, tool_name, arguments, status, error) VALUES ($1,$2,$3,$4,'not_configured',$5)",
            server_id,
            principal.user_id,
            body.tool_name,
            body.arguments,
            "MCP URL is not configured",
        )
        raise AppError("mcp_not_configured", "This MCP server has no URL. Set it through configuration; the call was not simulated.", 409)
    started = __import__("time").perf_counter()
    try:
        async with httpx.AsyncClient(timeout=server["timeout_seconds"] or 20) as client:
            response = await client.post(
                server["base_url"].rstrip("/"),
                json={"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": body.tool_name, "arguments": body.arguments}},
                headers=_mcp_headers(server),
            )
            response.raise_for_status()
            result = response.json()
        status, error = "ok", None
    except httpx.HTTPError as exc:
        result, status, error = None, "error", str(exc)[:400]
    duration = int((__import__("time").perf_counter() - started) * 1000)
    await conn.execute(
        "INSERT INTO ai.mcp_tool_logs (server_id, user_id, tool_name, arguments, status, result, error, duration_ms) VALUES ($1,$2,$3,$4,$5,$6,$7,$8)",
        server_id,
        principal.user_id,
        body.tool_name,
        body.arguments,
        status,
        result,
        error,
        duration,
    )
    await write_audit(conn, principal, "mcp.invoked", "mcp_server", server_id, after={"tool": body.tool_name, "status": status}, trace_id=trace_id(request))
    if status != "ok":
        raise AppError("mcp_unreachable", error or "MCP tool call failed", 503)
    return {"status": status, "result": result, "duration_ms": duration}


@router.get("/api/v1/training/datasets")
async def datasets(conn=Depends(connection), _: Principal = Depends(require("training.read", "training.manage"))):
    rows = await conn.fetch(
        """
        SELECT d.*, COALESCE((SELECT max(version_no) FROM ai.dataset_versions v WHERE v.dataset_id = d.id), 0) AS latest_version
        FROM ai.training_datasets d ORDER BY d.created_at DESC
        """
    )
    return [dump(row) for row in rows]


@router.post("/api/v1/training/datasets", status_code=201)
async def create_dataset(body: DatasetBody, request: Request, conn=Depends(connection), principal: Principal = Depends(require("training.manage"))):
    if body.dataset_type not in {"knowledge", "prompt_eval", "summarization_eval", "embedding_eval", "fine_tune"}:
        raise bad_request("Unknown dataset type")
    if body.contains_personal_data and not body.governance_approved:
        raise bad_request("Personal HR data cannot enter a training dataset without governance approval")
    async with conn.transaction():
        dataset = await conn.fetchrow(
            """
            INSERT INTO ai.training_datasets (name, dataset_type, description, contains_personal_data, governance_approved, status, created_by)
            VALUES ($1,$2,$3,$4,$5,'draft',$6) RETURNING *
            """,
            body.name,
            body.dataset_type,
            body.description,
            body.contains_personal_data,
            body.governance_approved,
            principal.user_id,
        )
        version = await conn.fetchrow(
            "INSERT INTO ai.dataset_versions (dataset_id, version_no, source_document_ids, notes, created_by) VALUES ($1,1,$2,$3,$4) RETURNING *",
            dataset["id"],
            body.source_document_ids,
            "Initial version",
            principal.user_id,
        )
        await write_audit(conn, principal, "training.dataset_created", "training_dataset", dataset["id"], after={"type": body.dataset_type}, trace_id=trace_id(request))
    return {**dump(dataset), "version": dump(version)}


@router.post("/api/v1/training/datasets/{dataset_id}/decision")
async def decide_dataset(dataset_id: UUID, body: DatasetDecision, request: Request, conn=Depends(connection), principal: Principal = Depends(require("training.manage"))):
    status = "approved" if body.decision == "approve" else "rejected" if body.decision == "reject" else None
    if status is None:
        raise bad_request("Decision must be approve or reject")
    row = await conn.fetchrow("UPDATE ai.training_datasets SET status = $2, updated_at = now() WHERE id = $1 RETURNING *", dataset_id, status)
    if row is None:
        raise not_found("Dataset not found")
    await write_audit(conn, principal, "training.dataset_decided", "training_dataset", dataset_id, after={"status": status, "notes": body.notes}, trace_id=trace_id(request))
    return dump(row)


@router.get("/api/v1/training/jobs")
async def jobs(conn=Depends(connection), _: Principal = Depends(require("training.read", "training.manage"))):
    rows = await conn.fetch(
        """
        SELECT j.*, d.name AS dataset_name, m.name AS model_name
        FROM ai.training_jobs j
        LEFT JOIN ai.training_datasets d ON d.id = j.dataset_id
        LEFT JOIN ai.model_registry m ON m.id = j.model_id
        ORDER BY j.created_at DESC LIMIT 100
        """
    )
    return [dump(row) for row in rows]


@router.get("/api/v1/training/jobs/{job_id}")
async def job_detail(job_id: UUID, conn=Depends(connection), _: Principal = Depends(require("training.read", "training.manage"))):
    row = await conn.fetchrow("SELECT * FROM ai.training_jobs WHERE id = $1", job_id)
    if row is None:
        raise not_found("Training job not found")
    artifacts = [dump(item) for item in await conn.fetch("SELECT * FROM ai.training_artifacts WHERE job_id = $1", job_id)]
    return {**dump(row), "artifacts": artifacts}


@router.post("/api/v1/training/jobs", status_code=202)
async def create_job(body: JobBody, request: Request, conn=Depends(connection), principal: Principal = Depends(require("training.manage"))):
    if body.pipeline_type not in PIPELINE_TYPES:
        raise bad_request("Unknown pipeline type")
    if body.pipeline_type == "fine_tune":
        dataset = await conn.fetchrow("SELECT * FROM ai.training_datasets WHERE id = $1", body.dataset_id) if body.dataset_id else None
        if dataset and dataset["contains_personal_data"] and not dataset["governance_approved"]:
            raise bad_request("Fine-tune jobs cannot use personal HR data without governance approval")
    row = await conn.fetchrow(
        """
        INSERT INTO ai.training_jobs (pipeline_type, dataset_id, model_id, status, stage, created_by)
        VALUES ($1,$2,$3,'queued','queued',$4) RETURNING *
        """,
        body.pipeline_type,
        body.dataset_id,
        body.model_id,
        principal.user_id,
    )
    await write_audit(conn, principal, "training.job_created", "training_job", row["id"], after={"pipeline_type": body.pipeline_type}, trace_id=trace_id(request))
    return dump(row)


@router.post("/api/v1/training/jobs/{job_id}/cancel")
async def cancel_job(job_id: UUID, request: Request, conn=Depends(connection), principal: Principal = Depends(require("training.manage"))):
    row = await conn.fetchrow(
        "UPDATE ai.training_jobs SET status = 'cancelled', stage = 'cancelled', finished_at = now() WHERE id = $1 AND status IN ('queued','running','validating') RETURNING *",
        job_id,
    )
    if row is None:
        raise bad_request("Only queued or running jobs can be cancelled")
    await write_audit(conn, principal, "training.job_cancelled", "training_job", job_id, trace_id=trace_id(request))
    return dump(row)


@router.post("/api/v1/training/jobs/{job_id}/retry")
async def retry_job(job_id: UUID, request: Request, conn=Depends(connection), principal: Principal = Depends(require("training.manage"))):
    current = await conn.fetchrow("SELECT * FROM ai.training_jobs WHERE id = $1", job_id)
    if current is None:
        raise not_found("Training job not found")
    if current["status"] not in {"failed", "cancelled", "unsupported"}:
        raise bad_request("Only failed, cancelled, or unsupported jobs can be retried")
    if current["pipeline_type"] == "fine_tune":
        raise AppError("training_unsupported", "Fine-tuning is not supported in this environment. Configure a training adapter before retrying.", 409)
    row = await conn.fetchrow(
        "UPDATE ai.training_jobs SET status = 'queued', stage = 'queued', error = NULL, progress = 0, started_at = NULL, finished_at = NULL WHERE id = $1 RETURNING *",
        job_id,
    )
    await write_audit(conn, principal, "training.job_retried", "training_job", job_id, trace_id=trace_id(request))
    return dump(row)


def _mcp_headers(server) -> dict:
    headers = {"Content-Type": "application/json"}
    secret_ref = server["secret_ref"]
    if secret_ref:
        import os

        token = os.getenv(secret_ref)
        if token:
            headers["Authorization"] = f"Bearer {token}"
    return headers


async def process_training_job(conn, settings) -> bool:
    async with conn.transaction():
        job = await conn.fetchrow(
            """
            UPDATE ai.training_jobs SET status = 'running', stage = 'running', started_at = COALESCE(started_at, now())
            WHERE id = (
                SELECT id FROM ai.training_jobs WHERE status = 'queued' ORDER BY created_at FOR UPDATE SKIP LOCKED LIMIT 1
            ) RETURNING *
            """
        )
        if job is None:
            return False
        logs = list(job["logs"] or [])
        try:
            if job["pipeline_type"] == "fine_tune":
                logs.append("Fine-tuning adapter is not configured. The job is marked unsupported rather than simulated.")
                await conn.execute(
                    "UPDATE ai.training_jobs SET status = 'unsupported', stage = 'unsupported', error = $2, logs = $3, progress = 100, finished_at = now() WHERE id = $1",
                    job["id"],
                    "Fine-tuning is not supported by the configured infrastructure.",
                    logs,
                )
                return True
            if job["pipeline_type"] == "knowledge_index":
                docs = await conn.fetch("SELECT id FROM knowledge.documents WHERE status = 'approved'")
                queued = 0
                for document in docs:
                    version = await conn.fetchrow("SELECT id FROM knowledge.document_versions WHERE document_id = $1 ORDER BY version_no DESC LIMIT 1", document["id"])
                    if version:
                        await conn.execute("INSERT INTO knowledge.processing_jobs (document_version_id) VALUES ($1)", version["id"])
                        queued += 1
                logs.append(f"Queued RAG indexing for {queued} approved documents. This is not model training.")
                await conn.execute(
                    "UPDATE ai.training_jobs SET status = 'completed', stage = 'published', progress = 100, logs = $2, metrics = $3, finished_at = now() WHERE id = $1",
                    job["id"],
                    logs,
                    {"documents_queued": queued, "kind": "rag_index"},
                )
                return True
            if job["pipeline_type"] == "embedding_eval":
                vectors = await embed_texts(settings, ["PeoplePulse embedding evaluation probe"])
                if vectors is None:
                    raise AppError("embedding_unavailable", "Embedding provider is mock or unreachable. No evaluation score was invented.", 409)
                logs.append(f"Received {len(vectors[0])} dimensions from {settings.embedding_model}.")
                await conn.execute(
                    "UPDATE ai.training_jobs SET status = 'completed', stage = 'evaluated', progress = 100, logs = $2, metrics = $3, finished_at = now() WHERE id = $1",
                    job["id"],
                    logs,
                    {"dimension": len(vectors[0]), "model": settings.embedding_model},
                )
                return True
            if job["pipeline_type"] == "prompt_eval":
                try:
                    parsed, usage = await complete_json(settings, system="Return JSON {\"ok\": true, \"echo\": \"ping\"}.", user="ping")
                    logs.append("Structured JSON completion succeeded.")
                    await conn.execute(
                        "UPDATE ai.training_jobs SET status = 'completed', stage = 'evaluated', progress = 100, logs = $2, metrics = $3, token_usage = $4, finished_at = now() WHERE id = $1",
                        job["id"],
                        logs,
                        {"ok": parsed.get("ok"), "provider": settings.llm_provider},
                        usage,
                    )
                except AppError as exc:
                    text, usage = await complete_text(settings, system="Echo ping.", user="ping")
                    logs.append(exc.message)
                    logs.append("Fell back to labeled or plain text completion.")
                    await conn.execute(
                        "UPDATE ai.training_jobs SET status = 'completed', stage = 'evaluated', progress = 100, logs = $2, metrics = $3, token_usage = $4, finished_at = now() WHERE id = $1",
                        job["id"],
                        logs,
                        {"fallback": True, "preview": text[:200], "provider": settings.llm_provider},
                        usage,
                    )
                return True
            if job["pipeline_type"] == "summarization_eval":
                version = await conn.fetchrow("SELECT extracted_text FROM knowledge.document_versions ORDER BY created_at DESC LIMIT 1")
                text, usage = await complete_text(settings, system="Summarize faithfully.", user=(version["extracted_text"] if version else "No document text is available.")[:4000])
                logs.append("Summarization evaluation used complete_text. RAG indexing is a separate pipeline.")
                await conn.execute(
                    "UPDATE ai.training_jobs SET status = 'completed', stage = 'evaluated', progress = 100, logs = $2, metrics = $3, token_usage = $4, finished_at = now() WHERE id = $1",
                    job["id"],
                    logs,
                    {"preview": text[:300], "provider": settings.llm_provider},
                    usage,
                )
                return True
            if job["pipeline_type"] == "dataset_prep":
                dataset = await conn.fetchrow("SELECT * FROM ai.training_datasets WHERE id = $1", job["dataset_id"]) if job["dataset_id"] else None
                if dataset is None:
                    raise bad_request("Dataset is required for dataset_prep")
                logs.append("Validated dataset metadata and retained the current version. No private HR export was created.")
                await conn.execute("UPDATE ai.training_datasets SET status = 'validated', updated_at = now() WHERE id = $1 AND status = 'draft'", dataset["id"])
                await conn.execute(
                    "UPDATE ai.training_jobs SET status = 'completed', stage = 'validated', progress = 100, logs = $2, metrics = $3, finished_at = now() WHERE id = $1",
                    job["id"],
                    logs,
                    {"dataset": dataset["name"], "type": dataset["dataset_type"]},
                )
                return True
            if job["pipeline_type"] == "model_register":
                status = await provider_status(settings)
                await conn.execute(
                    "UPDATE ai.model_registry SET last_health = $2, last_checked_at = now(), updated_at = now() WHERE id = COALESCE($1, id)",
                    job["model_id"],
                    status,
                )
                logs.append("Refreshed model registry health from the configured provider.")
                await conn.execute(
                    "UPDATE ai.training_jobs SET status = 'completed', stage = 'registered', progress = 100, logs = $2, metrics = $3, finished_at = now() WHERE id = $1",
                    job["id"],
                    logs,
                    status,
                )
                return True
            raise bad_request("Unknown pipeline type")
        except AppError as exc:
            logs.append(exc.message)
            await conn.execute(
                "UPDATE ai.training_jobs SET status = 'failed', stage = 'failed', error = $2, logs = $3, finished_at = now() WHERE id = $1",
                job["id"],
                exc.message,
                logs,
            )
        except Exception as exc:
            logs.append(str(exc)[:400])
            await conn.execute(
                "UPDATE ai.training_jobs SET status = 'failed', stage = 'failed', error = $2, logs = $3, finished_at = now() WHERE id = $1",
                job["id"],
                str(exc)[:400],
                logs,
            )
    return True
