import os
import time
import uuid
from datetime import datetime, timezone

import httpx
import uvicorn
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response
from redis.asyncio import Redis

from peoplepulse_common.settings import get_settings

settings = get_settings()
app = FastAPI(title="api-gateway", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

ROUTES = [
    ("/api/v1/auth", settings.identity_url),
    ("/api/v1/users", settings.identity_url),
    ("/api/v1/roles", settings.identity_url),
    ("/api/v1/permissions", settings.identity_url),
    ("/api/v1/departments", settings.organization_url),
    ("/api/v1/teams", settings.organization_url),
    ("/api/v1/locations", settings.organization_url),
    ("/api/v1/designations", settings.organization_url),
    ("/api/v1/organization", settings.organization_url),
    ("/api/v1/settings", settings.organization_url),
    ("/api/v1/approval-workflows", settings.organization_url),
    ("/api/v1/approvals", settings.organization_url),
    ("/api/v1/integrations", settings.organization_url),
    ("/api/v1/employees", settings.employee_url),
    ("/api/v1/manager", settings.employee_url),
    ("/api/v1/resume-jobs", settings.employee_url),
    ("/api/v1/attendance", settings.attendance_url),
    ("/api/v1/shifts", settings.attendance_url),
    ("/api/v1/leave", settings.leave_url),
    ("/api/v1/holidays", settings.leave_url),
    ("/api/v1/skills", settings.skills_url),
    ("/api/v1/learning-plans", settings.skills_url),
    ("/api/v1/jobs", settings.recruitment_url),
    ("/api/v1/candidates", settings.recruitment_url),
    ("/api/v1/applications", settings.recruitment_url),
    ("/api/v1/recruitment", settings.recruitment_url),
    ("/api/v1/interview-workflows", settings.interview_url),
    ("/api/v1/interviews", settings.interview_url),
    ("/api/v1/offers", settings.onboarding_url),
    ("/api/v1/onboarding-tasks", settings.onboarding_url),
    ("/api/v1/clients", settings.client_project_url),
    ("/api/v1/contracts", settings.client_project_url),
    ("/api/v1/projects", settings.client_project_url),
    ("/api/v1/allocations", settings.resource_url),
    ("/api/v1/resources", settings.resource_url),
    ("/api/v1/utilization", settings.resource_url),
    ("/api/v1/backups", settings.resource_url),
    ("/api/v1/knowledge", settings.knowledge_url),
    ("/api/v1/agents", settings.ai_url),
    ("/api/v1/agent-runs", settings.ai_url),
    ("/api/v1/ai", settings.ai_url),
    ("/api/v1/models", settings.ai_url),
    ("/api/v1/mcp", settings.ai_url),
    ("/api/v1/training", settings.ai_url),
    ("/api/v1/notifications", settings.notification_url),
    ("/api/v1/audit-events", settings.audit_url),
]
HOP = {"host", "content-length", "connection", "transfer-encoding"}


def target_for(path: str) -> str | None:
    matches = [item for item in ROUTES if path == item[0] or path.startswith(item[0] + "/")]
    if not matches:
        return None
    return max(matches, key=lambda item: len(item[0]))[1]


@app.on_event("startup")
async def startup():
    app.state.client = httpx.AsyncClient(timeout=300)
    app.state.redis = Redis.from_url(settings.redis_url, decode_responses=True)


@app.on_event("shutdown")
async def shutdown():
    await app.state.client.aclose()
    await app.state.redis.aclose()


@app.get("/health")
async def health():
    return {"status": "ok", "service": "api-gateway"}


@app.get("/ready")
async def ready():
    return {"status": "ready", "service": "api-gateway"}


async def limited(request: Request) -> bool:
    try:
        bucket = datetime.now(timezone.utc).strftime("%Y%m%d%H%M")
        ip = request.client.host if request.client else "unknown"
        key = f"rl:{ip}:{bucket}"
        count = await app.state.redis.incr(key)
        if count == 1:
            await app.state.redis.expire(key, 70)
        return count > settings.rate_limit_per_minute
    except Exception:
        return False


@app.api_route("/api/v1/{path:path}", methods=["GET", "POST", "PUT", "PATCH", "DELETE"])
async def proxy(path: str, request: Request):
    if path == "dashboard/overview":
        return await overview(request)
    if await limited(request):
        return JSONResponse(status_code=429, content={"error": {"code": "rate_limited", "message": "Too many requests"}})
    upstream = target_for("/api/v1/" + path)
    if upstream is None:
        return JSONResponse(status_code=404, content={"error": {"code": "not_found", "message": "No service owns this path"}})
    trace = request.headers.get("x-request-id") or str(uuid.uuid4())
    headers = {key: value for key, value in request.headers.items() if key.lower() not in HOP}
    headers["X-Request-ID"] = trace
    body = await request.body()
    started = time.perf_counter()
    try:
        response = await app.state.client.request(
            request.method,
            f"{upstream.rstrip('/')}/api/v1/{path}",
            params=request.query_params,
            content=body,
            headers=headers,
        )
    except httpx.HTTPError:
        return JSONResponse(status_code=503, content={"error": {"code": "upstream_unavailable", "message": "The service that owns this API is unavailable", "trace_id": trace}})
    passthrough = {key: value for key, value in response.headers.items() if key.lower() not in HOP | {"content-encoding"}}
    passthrough["X-Request-ID"] = trace
    passthrough["X-PeoplePulse-Gateway-Time"] = str(int((time.perf_counter() - started) * 1000))
    return Response(content=response.content, status_code=response.status_code, headers=passthrough, media_type=response.headers.get("content-type"))


@app.get("/api/v1/dashboard/overview")
async def overview(request: Request):
    trace = request.headers.get("x-request-id") or str(uuid.uuid4())
    headers = {"Authorization": request.headers.get("authorization", ""), "X-Request-ID": trace}
    cards = {}
    calls = {
        "employees": f"{settings.employee_url}/api/v1/employees/stats",
        "attendance": f"{settings.attendance_url}/api/v1/attendance/stats",
        "leave": f"{settings.leave_url}/api/v1/leave/stats",
        "jobs": f"{settings.recruitment_url}/api/v1/jobs/stats",
        "utilization": f"{settings.resource_url}/api/v1/utilization/summary",
    }
    for name, url in calls.items():
        try:
            response = await app.state.client.get(url, headers=headers)
            cards[name] = response.json() if response.status_code < 400 else {"unavailable": True, "status": response.status_code}
        except httpx.HTTPError:
            cards[name] = {"unavailable": True}
    return {"cards": cards, "trace_id": trace}


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=int(os.getenv("PORT", "8080")))
