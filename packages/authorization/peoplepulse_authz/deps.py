from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from peoplepulse_auth.principal import Principal
from peoplepulse_auth.tokens import decode_access_token
from peoplepulse_common.errors import forbidden, unauthorized

_bearer = HTTPBearer(auto_error=False)


async def get_principal(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
) -> Principal:
    if credentials is None or not credentials.credentials:
        raise unauthorized()
    principal = decode_access_token(request.app.state.settings, credentials.credentials)
    principal_trace = getattr(request.state, "trace_id", None)
    request.state.principal = principal
    request.state.trace_id = getattr(request.state, "trace_id", principal_trace)
    return principal


def require(*codes: str):
    async def dependency(principal: Principal = Depends(get_principal)) -> Principal:
        if not principal.has(*codes):
            raise forbidden()
        return principal

    return dependency
