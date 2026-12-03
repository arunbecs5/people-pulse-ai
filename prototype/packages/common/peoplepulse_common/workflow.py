from uuid import UUID

from peoplepulse_auth.principal import Principal
from peoplepulse_common.errors import bad_request, forbidden, not_found
from peoplepulse_common.serializers import dump


async def open_approval(
    conn,
    *,
    workflow_code: str,
    module: str,
    entity_type: str,
    entity_id: UUID,
    requester_id: UUID | None,
    requester_employee_id: UUID | None,
    payload: dict,
) -> dict:
    workflow = await conn.fetchrow("SELECT id FROM public.approval_workflows WHERE code = $1 AND active", workflow_code)
    if workflow is None:
        raise bad_request(f"Approval workflow {workflow_code} is not configured")
    steps = await conn.fetch(
        "SELECT * FROM public.approval_workflow_steps WHERE workflow_id = $1 ORDER BY step_order",
        workflow["id"],
    )
    active_steps = [step for step in steps if payload.get("exception") or not step["is_exception_step"]]
    if not active_steps:
        raise bad_request("Approval workflow has no applicable steps")
    row = await conn.fetchrow(
        """
        INSERT INTO public.approval_requests
        (workflow_id, module, entity_type, entity_id, requester_id, requester_employee_id, current_step, payload)
        VALUES ($1,$2,$3,$4,$5,$6,$7,$8)
        RETURNING *
        """,
        workflow["id"],
        module,
        entity_type,
        entity_id,
        requester_id,
        requester_employee_id,
        active_steps[0]["step_order"],
        payload,
    )
    return dump(row)


async def decide_approval(conn, request_id: UUID, actor: Principal, decision: str, notes: str | None) -> dict:
    if decision not in {"approve", "reject", "escalate"}:
        raise bad_request("Decision must be approve, reject, or escalate")
    async with conn.transaction():
        request = await conn.fetchrow("SELECT * FROM public.approval_requests WHERE id = $1 FOR UPDATE", request_id)
        if request is None:
            raise not_found("Approval request not found")
        if request["status"] != "pending":
            raise bad_request("This request is no longer pending")
        if actor.user_id == request["requester_id"] or (
            actor.employee_id and request["requester_employee_id"] and actor.employee_id == request["requester_employee_id"]
        ):
            raise forbidden("You cannot approve your own request")
        steps = await conn.fetch(
            "SELECT * FROM public.approval_workflow_steps WHERE workflow_id = $1 ORDER BY step_order",
            request["workflow_id"],
        )
        payload = request["payload"] or {}
        active = [step for step in steps if payload.get("exception") or not step["is_exception_step"]]
        current = next((step for step in active if step["step_order"] == request["current_step"]), None)
        if current is None:
            raise bad_request("The current approval step is not configured")
        await _assert_approver(conn, current, actor, request["requester_employee_id"])
        await conn.execute(
            "INSERT INTO public.approval_decisions (request_id, step_order, actor_id, decision, notes) VALUES ($1,$2,$3,$4,$5)",
            request_id,
            current["step_order"],
            actor.user_id,
            decision,
            notes,
        )
        if decision in {"reject", "escalate"}:
            status = "rejected" if decision == "reject" else "pending"
            updated = await conn.fetchrow(
                "UPDATE public.approval_requests SET status = $2, updated_at = now() WHERE id = $1 RETURNING *",
                request_id,
                status if decision == "reject" else "pending",
            )
            if decision == "escalate":
                updated = await _advance(conn, request_id, active, current["step_order"], force_exception=True)
            return dump(updated)
        return dump(await _advance(conn, request_id, active, current["step_order"], force_exception=False))


async def _advance(conn, request_id, active, current_order: int, force_exception: bool):
    upcoming = [step for step in active if step["step_order"] > current_order]
    if force_exception:
        exception_steps = [step for step in upcoming if step["is_exception_step"]]
        upcoming = exception_steps or upcoming
    if not upcoming:
        return await conn.fetchrow(
            "UPDATE public.approval_requests SET status = 'approved', updated_at = now() WHERE id = $1 RETURNING *",
            request_id,
        )
    return await conn.fetchrow(
        "UPDATE public.approval_requests SET current_step = $2, status = 'pending', updated_at = now() WHERE id = $1 RETURNING *",
        request_id,
        upcoming[0]["step_order"],
    )


async def _assert_approver(conn, step, actor: Principal, requester_employee_id) -> None:
    if step["approver_type"] == "role":
        if step["approver_role_code"] not in actor.roles and "super_admin" not in actor.roles and "admin" not in actor.roles:
            raise forbidden("Your role cannot approve this step")
        return
    if requester_employee_id is None or actor.employee_id is None:
        raise forbidden("A reporting manager must approve this step")
    manager_id = await conn.fetchval("SELECT manager_id FROM public.employees WHERE id = $1", requester_employee_id)
    if actor.employee_id != manager_id and "super_admin" not in actor.roles:
        raise forbidden("Only the reporting manager can approve this step")
