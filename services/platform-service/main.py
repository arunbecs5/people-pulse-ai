import asyncio
import json
import os

import uvicorn
from redis.asyncio import Redis
from redis.exceptions import ResponseError

from peoplepulse_common.domains import domain_dir, load_module, load_router
from peoplepulse_common.factory import create_service

identity = load_router("identity")
organization = load_router("organization")
notification = load_router("notification")
audit = load_router("audit")
bootstrap = load_module("peoplepulse_domain_identity_bootstrap", domain_dir("identity") / "bootstrap.py")


async def _consume(app, stop: asyncio.Event) -> None:
    redis = Redis.from_url(app.state.settings.redis_url, decode_responses=True)
    try:
        await redis.xgroup_create("pp.events", "notifications", id="0", mkstream=True)
    except ResponseError:
        pass
    while not stop.is_set():
        try:
            batches = await redis.xreadgroup("notifications", "platform-service", {"pp.events": ">"}, count=20, block=2000)
        except Exception:
            await asyncio.sleep(2)
            continue
        for _stream, messages in batches or []:
            for message_id, fields in messages:
                try:
                    event = json.loads(fields["event"])
                    if event.get("event_type") == "notification.requested":
                        payload = event["payload"]
                        async with app.state.pool.acquire() as conn:
                            for user_id in payload.get("user_ids") or []:
                                await conn.execute(
                                    """
                                    INSERT INTO public.notifications (user_id, title, body, category, entity_type, entity_id, event_id)
                                    VALUES ($1,$2,$3,$4,$5,$6,$7)
                                    ON CONFLICT (event_id, user_id) WHERE event_id IS NOT NULL DO NOTHING
                                    """,
                                    user_id,
                                    payload.get("title") or "Notification",
                                    payload.get("body") or "",
                                    payload.get("category") or "general",
                                    payload.get("entity_type"),
                                    payload.get("entity_id"),
                                    event["id"],
                                )
                    await redis.xack("pp.events", "notifications", message_id)
                except Exception:
                    await asyncio.sleep(0)


app = create_service(
    "platform-service",
    [identity, organization, notification, audit],
    startup=bootstrap.ensure_admin,
    outbox_schemas=["identity", "public"],
    background=_consume,
)

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=int(os.getenv("PORT", "8000")))
