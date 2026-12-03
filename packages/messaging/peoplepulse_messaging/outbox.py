import asyncio
import json
import logging
from uuid import UUID

from redis.asyncio import Redis

from peoplepulse_common.serializers import dump

log = logging.getLogger(__name__)
ALLOWED_SCHEMAS = {"identity", "public", "recruitment", "resume", "delivery", "knowledge", "ai"}


async def enqueue(conn, schema: str, aggregate_type: str, aggregate_id: UUID | None, event_type: str, payload: dict) -> None:
    if schema not in ALLOWED_SCHEMAS:
        raise RuntimeError(f"Outbox schema is not allowed: {schema}")
    await conn.execute(
        f"INSERT INTO {schema}.outbox_events (aggregate_type, aggregate_id, event_type, payload) VALUES ($1,$2,$3,$4)",
        aggregate_type,
        aggregate_id,
        event_type,
        payload,
    )


async def notify(conn, schema: str, user_ids: list, title: str, body: str, category: str, entity_type: str, entity_id) -> None:
    recipients = [str(user_id) for user_id in user_ids if user_id]
    if not recipients:
        return
    await enqueue(
        conn,
        schema,
        entity_type,
        entity_id if isinstance(entity_id, UUID) else None,
        "notification.requested",
        {
            "user_ids": recipients,
            "title": title,
            "body": body,
            "category": category,
            "entity_type": entity_type,
            "entity_id": str(entity_id) if entity_id else None,
        },
    )


async def publish_loop(pool, schema: str, redis_url: str, stop: asyncio.Event) -> None:
    if schema not in ALLOWED_SCHEMAS or not redis_url:
        return
    redis = Redis.from_url(redis_url, decode_responses=True)
    try:
        while not stop.is_set():
            try:
                async with pool.acquire() as conn:
                    async with conn.transaction():
                        rows = await conn.fetch(
                            f"""
                            SELECT id, aggregate_type, aggregate_id, event_type, payload, created_at
                            FROM {schema}.outbox_events
                            WHERE published_at IS NULL AND attempts < 8
                            ORDER BY created_at
                            FOR UPDATE SKIP LOCKED
                            LIMIT 25
                            """
                        )
                        for row in rows:
                            event = dump(dict(row))
                            try:
                                await redis.xadd("pp.events", {"event": json.dumps(event)}, maxlen=10000, approximate=True)
                                await conn.execute(
                                    f"UPDATE {schema}.outbox_events SET published_at = now() WHERE id = $1",
                                    row["id"],
                                )
                            except Exception as exc:
                                await conn.execute(
                                    f"UPDATE {schema}.outbox_events SET attempts = attempts + 1, last_error = $2 WHERE id = $1",
                                    row["id"],
                                    str(exc)[:500],
                                )
            except Exception:
                log.exception("outbox publisher failed", extra={"path": schema})
            try:
                await asyncio.wait_for(stop.wait(), timeout=2)
            except TimeoutError:
                continue
    finally:
        await redis.aclose()
