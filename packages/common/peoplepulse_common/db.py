from fastapi import Request


async def connection(request: Request):
    async with request.app.state.pool.acquire() as conn:
        yield conn


def trace_id(request: Request) -> str | None:
    return getattr(request.state, "trace_id", None)


def client_meta(request: Request) -> tuple[str | None, str | None]:
    host = request.client.host if request.client else None
    return host, request.headers.get("user-agent")
