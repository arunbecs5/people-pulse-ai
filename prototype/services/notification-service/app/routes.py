from uuid import UUID

from fastapi import APIRouter, Depends

from peoplepulse_auth.principal import Principal
from peoplepulse_authz.deps import require
from peoplepulse_common.db import connection
from peoplepulse_common.serializers import dump

router = APIRouter()


@router.get("/api/v1/notifications")
async def notifications(conn=Depends(connection), principal: Principal = Depends(require("notification.read"))):
    rows = await conn.fetch(
        "SELECT * FROM public.notifications WHERE user_id = $1 ORDER BY created_at DESC LIMIT 50",
        principal.user_id,
    )
    return [dump(row) for row in rows]


@router.post("/api/v1/notifications/{notification_id}/read")
async def mark_read(notification_id: UUID, conn=Depends(connection), principal: Principal = Depends(require("notification.read"))):
    row = await conn.fetchrow(
        "UPDATE public.notifications SET read_at = now() WHERE id = $1 AND user_id = $2 RETURNING *",
        notification_id,
        principal.user_id,
    )
    return dump(row) if row else {"status": "not_found"}
