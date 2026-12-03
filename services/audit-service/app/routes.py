from fastapi import APIRouter, Depends

from peoplepulse_auth.principal import Principal
from peoplepulse_authz.deps import require
from peoplepulse_common.db import connection
from peoplepulse_common.paging import PageParams, page_payload
from peoplepulse_common.serializers import dump

router = APIRouter()


@router.get("/api/v1/audit-events")
async def events(page: int = 1, page_size: int = 20, action: str | None = None, entity_type: str | None = None, conn=Depends(connection), _: Principal = Depends(require("audit.read"))):
    params = PageParams(page=page, page_size=page_size)
    filters = ["TRUE"]
    values: list = []
    if action:
        values.append(action)
        filters.append(f"action = ${len(values)}")
    if entity_type:
        values.append(entity_type)
        filters.append(f"entity_type = ${len(values)}")
    where = " AND ".join(filters)
    total = await conn.fetchval(f"SELECT count(*) FROM public.audit_events WHERE {where}", *values)
    rows = await conn.fetch(
        f"SELECT * FROM public.audit_events WHERE {where} ORDER BY occurred_at DESC LIMIT ${len(values)+1} OFFSET ${len(values)+2}",
        *values,
        params.page_size,
        params.offset,
    )
    return page_payload([dump(row) for row in rows], total, params)
