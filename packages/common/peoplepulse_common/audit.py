from uuid import UUID

from peoplepulse_auth.principal import Principal


async def write_audit(
    conn,
    principal: Principal | None,
    action: str,
    entity_type: str,
    entity_id: UUID | None,
    *,
    before=None,
    after=None,
    trace_id: str | None = None,
    metadata: dict | None = None,
    ip_address: str | None = None,
    user_agent: str | None = None,
) -> None:
    await conn.execute(
        """
        INSERT INTO public.audit_events
        (actor_id, actor_type, action, entity_type, entity_id, before_state, after_state, ip_address, user_agent, trace_id, metadata)
        VALUES ($1, 'user', $2, $3, $4, $5, $6, $7, $8, $9, $10)
        """,
        principal.user_id if principal else None,
        action,
        entity_type,
        entity_id,
        before,
        after,
        ip_address,
        user_agent,
        trace_id,
        metadata or {},
    )
