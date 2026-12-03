import secrets
from datetime import datetime, timedelta, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel, Field

from peoplepulse_auth.passwords import hash_password, verify_password
from peoplepulse_auth.principal import Principal
from peoplepulse_auth.tokens import broadest_scope, issue_access_token, token_hash
from peoplepulse_authz.deps import get_principal, require
from peoplepulse_common.audit import write_audit
from peoplepulse_common.db import client_meta, connection, trace_id
from peoplepulse_common.errors import bad_request, conflict, forbidden, not_found, unauthorized
from peoplepulse_common.paging import PageParams, page_payload
from peoplepulse_common.serializers import dump

router = APIRouter()


class LoginBody(BaseModel):
    email: str
    password: str


class UserBody(BaseModel):
    email: str
    full_name: str = Field(min_length=2, max_length=120)
    password: str
    role_codes: list[str] = Field(default_factory=lambda: ["employee"])
    scope_type: str = "self"
    employee_id: UUID | None = None


class RoleBody(BaseModel):
    code: str = Field(min_length=2, max_length=60)
    name: str
    description: str | None = None
    permission_codes: list[str] = Field(default_factory=list)


class PermissionUpdate(BaseModel):
    permission_codes: list[str]


async def _claims(conn, user_id: UUID) -> Principal:
    row = await conn.fetchrow(
        """
        SELECT u.id, u.email, u.full_name, u.employee_id, u.status,
               COALESCE(array_agg(DISTINCT r.code) FILTER (WHERE r.code IS NOT NULL), '{}') AS roles,
               COALESCE(array_agg(DISTINCT p.code) FILTER (WHERE p.code IS NOT NULL), '{}') AS permissions,
               COALESCE(array_agg(DISTINCT ur.scope_type) FILTER (WHERE ur.scope_type IS NOT NULL), '{}') AS scopes
        FROM identity.users u
        LEFT JOIN identity.user_roles ur ON ur.user_id = u.id
        LEFT JOIN identity.roles r ON r.id = ur.role_id
        LEFT JOIN identity.role_permissions rp ON rp.role_id = r.id
        LEFT JOIN identity.permissions p ON p.id = rp.permission_id
        WHERE u.id = $1
        GROUP BY u.id
        """,
        user_id,
    )
    if row is None or row["status"] != "active":
        raise unauthorized("Account is not active")
    department_id = None
    if row["employee_id"]:
        department_id = await conn.fetchval("SELECT department_id FROM public.employees WHERE id = $1", row["employee_id"])
    return Principal(
        sub=row["id"],
        email=row["email"],
        name=row["full_name"],
        employee_id=row["employee_id"],
        department_id=department_id,
        roles=list(row["roles"] or []),
        permissions=list(row["permissions"] or []),
        scope_type=broadest_scope(list(row["scopes"] or [])),
    )


def _public_user(principal: Principal) -> dict:
    return principal.model_dump(mode="json")


def _set_refresh(response: Response, request: Request, raw: str) -> None:
    settings = request.app.state.settings
    response.set_cookie(
        "pp_refresh",
        raw,
        httponly=True,
        samesite="lax",
        secure=settings.cookie_secure,
        path="/api/v1/auth",
        max_age=settings.refresh_ttl_seconds,
    )


async def _store_refresh(conn, request: Request, user_id: UUID) -> str:
    raw = secrets.token_urlsafe(48)
    settings = request.app.state.settings
    ip, agent = client_meta(request)
    await conn.execute(
        """
        INSERT INTO identity.refresh_tokens (user_id, token_hash, expires_at, user_agent, ip_address)
        VALUES ($1,$2,$3,$4,$5)
        """,
        user_id,
        token_hash(raw),
        datetime.now(timezone.utc) + timedelta(seconds=settings.refresh_ttl_seconds),
        agent,
        ip,
    )
    return raw


@router.post("/api/v1/auth/login")
async def login(body: LoginBody, request: Request, response: Response, conn=Depends(connection)):
    row = await conn.fetchrow("SELECT * FROM identity.users WHERE lower(email) = lower($1)", str(body.email))
    if row is None or not verify_password(body.password, row["password_hash"]) or row["status"] != "active":
        raise unauthorized("Email or password is incorrect")
    principal = await _claims(conn, row["id"])
    raw = await _store_refresh(conn, request, row["id"])
    await conn.execute("UPDATE identity.users SET last_login_at = now() WHERE id = $1", row["id"])
    ip, agent = client_meta(request)
    await write_audit(conn, principal, "auth.login", "user", row["id"], trace_id=trace_id(request), ip_address=ip, user_agent=agent)
    _set_refresh(response, request, raw)
    return {"access_token": issue_access_token(request.app.state.settings, principal), "token_type": "Bearer", "expires_in": request.app.state.settings.access_ttl_seconds, "user": _public_user(principal)}


@router.post("/api/v1/auth/refresh")
async def refresh(request: Request, response: Response, conn=Depends(connection)):
    if request.headers.get("x-peoplepulse-request") != "1":
        raise forbidden("Missing request header")
    raw = request.cookies.get("pp_refresh")
    if not raw:
        raise unauthorized("Refresh session is missing")
    async with conn.transaction():
        row = await conn.fetchrow(
            "SELECT * FROM identity.refresh_tokens WHERE token_hash = $1 FOR UPDATE",
            token_hash(raw),
        )
        if row is None or row["revoked_at"] is not None or row["expires_at"] < datetime.now(timezone.utc):
            raise unauthorized("Refresh session has expired")
        await conn.execute("UPDATE identity.refresh_tokens SET revoked_at = now() WHERE id = $1", row["id"])
        principal = await _claims(conn, row["user_id"])
        replacement = await _store_refresh(conn, request, row["user_id"])
    _set_refresh(response, request, replacement)
    return {"access_token": issue_access_token(request.app.state.settings, principal), "token_type": "Bearer", "expires_in": request.app.state.settings.access_ttl_seconds, "user": _public_user(principal)}


@router.post("/api/v1/auth/logout")
async def logout(request: Request, response: Response, conn=Depends(connection)):
    raw = request.cookies.get("pp_refresh")
    if raw:
        await conn.execute("UPDATE identity.refresh_tokens SET revoked_at = now() WHERE token_hash = $1 AND revoked_at IS NULL", token_hash(raw))
    response.delete_cookie("pp_refresh", path="/api/v1/auth")
    return {"status": "signed_out"}


@router.get("/api/v1/auth/me")
async def me(principal: Principal = Depends(get_principal)):
    return _public_user(principal)


@router.get("/api/v1/users")
async def list_users(request: Request, page: int = 1, page_size: int = 20, q: str | None = None, conn=Depends(connection), principal: Principal = Depends(require("identity.user.read"))):
    params = PageParams(page=page, page_size=page_size)
    where = "TRUE"
    values: list = []
    if q:
        values.append(f"%{q.lower()}%")
        where = "(lower(email) LIKE $1 OR lower(full_name) LIKE $1)"
    total = await conn.fetchval(f"SELECT count(*) FROM identity.users WHERE {where}", *values)
    rows = await conn.fetch(
        f"""
        SELECT u.id, u.email, u.full_name, u.status, u.employee_id, u.created_at, u.last_login_at,
               COALESCE(array_agg(DISTINCT r.code) FILTER (WHERE r.code IS NOT NULL), '{{}}') AS roles
        FROM identity.users u
        LEFT JOIN identity.user_roles ur ON ur.user_id = u.id
        LEFT JOIN identity.roles r ON r.id = ur.role_id
        WHERE {where}
        GROUP BY u.id
        ORDER BY u.full_name
        LIMIT ${len(values)+1} OFFSET ${len(values)+2}
        """,
        *values,
        params.page_size,
        params.offset,
    )
    return page_payload([dump(row) for row in rows], total, params)


@router.post("/api/v1/users", status_code=201)
async def create_user(body: UserBody, request: Request, conn=Depends(connection), principal: Principal = Depends(require("identity.user.invite"))):
    if body.scope_type not in {"self", "reporting_chain", "department", "assigned", "organization"}:
        raise bad_request("Unknown scope")
    if "super_admin" in body.role_codes and not principal.has("identity.role.manage"):
        raise forbidden("Only a super admin can grant the super admin role")
    try:
        password_hash = hash_password(body.password)
        async with conn.transaction():
            user_id = await conn.fetchval(
                "INSERT INTO identity.users (email, password_hash, full_name, status, employee_id) VALUES ($1,$2,$3,'active',$4) RETURNING id",
                str(body.email).lower(),
                password_hash,
                body.full_name,
                body.employee_id,
            )
            if body.employee_id:
                await conn.execute("UPDATE public.employees SET user_id = $1 WHERE id = $2", user_id, body.employee_id)
            await conn.execute(
                """
                INSERT INTO identity.user_roles (user_id, role_id, scope_type)
                SELECT $1, id, $3 FROM identity.roles WHERE code = ANY($2::text[])
                """,
                user_id,
                body.role_codes,
                body.scope_type,
            )
            await write_audit(conn, principal, "user.created", "user", user_id, after={"email": str(body.email).lower(), "roles": body.role_codes}, trace_id=trace_id(request))
    except Exception as exc:
        if "users_email_uq" in str(exc):
            raise conflict("A user with this email already exists") from exc
        raise
    return {"id": str(user_id)}


class UserRolesBody(BaseModel):
    role_codes: list[str]
    scope_type: str = "self"


@router.put("/api/v1/users/{user_id}/roles")
async def update_user_roles(user_id: UUID, body: UserRolesBody, request: Request, conn=Depends(connection), principal: Principal = Depends(require("identity.role.manage"))):
    if body.scope_type not in {"self", "reporting_chain", "department", "assigned", "organization"}:
        raise bad_request("Unknown scope")
    async with conn.transaction():
        await conn.execute("DELETE FROM identity.user_roles WHERE user_id = $1", user_id)
        result = await conn.execute(
            """
            INSERT INTO identity.user_roles (user_id, role_id, scope_type)
            SELECT $1, id, $3 FROM identity.roles WHERE code = ANY($2::text[])
            """,
            user_id,
            body.role_codes,
            body.scope_type,
        )
        await write_audit(conn, principal, "user.roles_updated", "user", user_id, after=body.model_dump(), trace_id=trace_id(request))
    return {"status": "updated", "result": result}


@router.patch("/api/v1/users/{user_id}")
async def update_user(user_id: UUID, request: Request, conn=Depends(connection), principal: Principal = Depends(require("identity.user.update"))):
    body = await request.json()
    status = body.get("status")
    if status and status not in {"active", "invited", "disabled"}:
        raise bad_request("Unknown status")
    if status == "disabled" and not principal.has("identity.user.disable"):
        raise forbidden()
    row = await conn.fetchrow(
        "UPDATE identity.users SET status = COALESCE($2, status), full_name = COALESCE($3, full_name), updated_at = now() WHERE id = $1 RETURNING id, email, status, full_name",
        user_id,
        status,
        body.get("full_name"),
    )
    if row is None:
        raise not_found("User not found")
    await write_audit(conn, principal, "user.updated", "user", user_id, after=dump(row), trace_id=trace_id(request))
    return dump(row)


@router.get("/api/v1/roles")
async def list_roles(conn=Depends(connection), _: Principal = Depends(require("identity.permission.read", "identity.role.manage", "identity.user.read"))):
    rows = await conn.fetch("SELECT id, code, name, description, is_system FROM identity.roles ORDER BY name")
    return [dump(row) for row in rows]


@router.post("/api/v1/roles", status_code=201)
async def create_role(body: RoleBody, request: Request, conn=Depends(connection), principal: Principal = Depends(require("identity.role.manage"))):
    async with conn.transaction():
        role_id = await conn.fetchval(
            "INSERT INTO identity.roles (code, name, description, is_system) VALUES ($1,$2,$3,false) RETURNING id",
            body.code,
            body.name,
            body.description,
        )
        if body.permission_codes:
            await conn.execute(
                """
                INSERT INTO identity.role_permissions (role_id, permission_id)
                SELECT $1, id FROM identity.permissions WHERE code = ANY($2::text[])
                """,
                role_id,
                body.permission_codes,
            )
        await write_audit(conn, principal, "role.created", "role", role_id, after=body.model_dump(), trace_id=trace_id(request))
    return {"id": str(role_id)}


@router.put("/api/v1/roles/{role_id}/permissions")
async def set_permissions(role_id: UUID, body: PermissionUpdate, request: Request, conn=Depends(connection), principal: Principal = Depends(require("identity.role.manage"))):
    role = await conn.fetchrow("SELECT * FROM identity.roles WHERE id = $1", role_id)
    if role is None:
        raise not_found("Role not found")
    if role["code"] == "super_admin":
        raise bad_request("The super admin role always keeps every permission")
    async with conn.transaction():
        await conn.execute("DELETE FROM identity.role_permissions WHERE role_id = $1", role_id)
        await conn.execute(
            """
            INSERT INTO identity.role_permissions (role_id, permission_id)
            SELECT $1, id FROM identity.permissions WHERE code = ANY($2::text[])
            """,
            role_id,
            body.permission_codes,
        )
        await write_audit(conn, principal, "role.permissions_updated", "role", role_id, after={"permissions": body.permission_codes}, trace_id=trace_id(request))
    return {"status": "updated"}


@router.get("/api/v1/permissions")
async def list_permissions(conn=Depends(connection), _: Principal = Depends(require("identity.permission.read", "identity.role.manage"))):
    rows = await conn.fetch("SELECT code, module, action, description FROM identity.permissions ORDER BY module, code")
    return [dump(row) for row in rows]


@router.get("/api/v1/roles/{role_id}/permissions")
async def role_permissions(role_id: UUID, conn=Depends(connection), _: Principal = Depends(require("identity.permission.read", "identity.role.manage"))):
    rows = await conn.fetch(
        """
        SELECT p.code FROM identity.role_permissions rp
        JOIN identity.permissions p ON p.id = rp.permission_id
        WHERE rp.role_id = $1 ORDER BY p.code
        """,
        role_id,
    )
    return [row["code"] for row in rows]
