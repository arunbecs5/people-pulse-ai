import logging

from peoplepulse_auth.passwords import hash_password

log = logging.getLogger(__name__)


async def ensure_admin(app) -> None:
    settings = app.state.settings
    if not settings.admin_password:
        log.info("ADMIN_PASSWORD is empty; skipping super admin bootstrap")
        return
    async with app.state.pool.acquire() as conn:
        existing = await conn.fetchrow("SELECT id FROM identity.users WHERE lower(email) = lower($1)", settings.admin_email)
        if existing:
            return
        password_hash = hash_password(settings.admin_password)
        async with conn.transaction():
            user_id = await conn.fetchval(
                "INSERT INTO identity.users (email, password_hash, full_name, status) VALUES ($1,$2,$3,'active') RETURNING id",
                settings.admin_email,
                password_hash,
                "PeoplePulse Admin",
            )
            employee_id = await conn.fetchval(
                """
                INSERT INTO public.employees (employee_code, user_id, first_name, last_name, work_email, status, employment_type)
                VALUES ('PP-' || nextval('public.employee_code_seq'), $1, 'PeoplePulse', 'Admin', $2, 'active', 'full_time')
                RETURNING id
                """,
                user_id,
                settings.admin_email,
            )
            await conn.execute("UPDATE identity.users SET employee_id = $2 WHERE id = $1", user_id, employee_id)
            await conn.execute(
                """
                INSERT INTO identity.user_roles (user_id, role_id, scope_type)
                SELECT $1, id, 'organization' FROM identity.roles WHERE code = 'super_admin'
                """,
                user_id,
            )
    log.info("Bootstrapped super admin %s", settings.admin_email)
