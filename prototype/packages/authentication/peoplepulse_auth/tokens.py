from datetime import datetime, timedelta, timezone
from uuid import UUID

import jwt

from peoplepulse_auth.principal import Principal
from peoplepulse_common.errors import unauthorized
from peoplepulse_common.settings import Settings

SCOPE_RANK = {"organization": 4, "department": 3, "reporting_chain": 2, "assigned": 1, "self": 0}


def broadest_scope(scopes: list[str]) -> str:
    if not scopes:
        return "self"
    return max(scopes, key=lambda item: SCOPE_RANK.get(item, 0))


def issue_access_token(settings: Settings, principal: Principal) -> str:
    now = datetime.now(timezone.utc)
    payload = principal.model_dump(mode="json")
    payload.update(
        {
            "iss": settings.jwt_issuer,
            "iat": int(now.timestamp()),
            "exp": int((now + timedelta(seconds=settings.access_ttl_seconds)).timestamp()),
        }
    )
    return jwt.encode(payload, settings.jwt_secret, algorithm="HS256")


def decode_access_token(settings: Settings, token: str) -> Principal:
    try:
        payload = jwt.decode(
            token,
            settings.jwt_secret,
            algorithms=["HS256"],
            issuer=settings.jwt_issuer,
            options={"require": ["exp", "sub"]},
        )
    except jwt.PyJWTError as exc:
        raise unauthorized("Invalid or expired session") from exc
    return Principal.model_validate(payload)


def token_hash(raw: str) -> str:
    import hashlib

    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def as_uuid(value) -> UUID | None:
    if value in (None, ""):
        return None
    return value if isinstance(value, UUID) else UUID(str(value))
