"""Load fictional local demo users and module records. Not for production."""

from __future__ import annotations

import asyncio
import os
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import asyncpg

ROOT = Path(__file__).resolve().parents[2]
for package in ("common", "authentication"):
    sys.path.insert(0, str(ROOT / "packages" / package))

from peoplepulse_auth.passwords import hash_password  # noqa: E402

PASSWORD = "ChangeMeNow!123"
DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://peoplepulse:change-me-db@localhost:5432/peoplepulse")
TODAY = date(2026, 12, 3)

PEOPLE = [
    ("alex.morgan@peoplepulse.demo", "Alex", "Morgan", "super_admin", "organization", "PP-1002", "Super Admin", "People & HR", "Leadership", "active"),
    ("nisha.rao@peoplepulse.demo", "Nisha", "Rao", "admin", "organization", "PP-1003", "Platform Admin", "People & HR", "Operations", "active"),
    ("divya.kumar@peoplepulse.demo", "Divya", "Kumar", "hr", "organization", "PP-1004", "HR Business Partner", "People & HR", "People Operations", "active"),
    ("kavya.menon@peoplepulse.demo", "Kavya", "Menon", "recruiter", "assigned", "PP-1005", "Recruiter", "People & HR", "People Operations", "active"),
    ("arjun.kumar@peoplepulse.demo", "Arjun", "Kumar", "hiring_manager,manager", "reporting_chain", "PP-1020", "Engineering Manager", "Engineering", "Platform", "active"),
    ("meera.iyer@peoplepulse.demo", "Meera", "Iyer", "manager,project_manager", "reporting_chain", "PP-1026", "Project Manager", "Delivery", "Client Delivery", "active"),
    ("priya.sharma@peoplepulse.demo", "Priya", "Sharma", "employee,interviewer", "self", "PP-1024", "Senior Python Engineer", "Engineering", "Platform", "active"),
    ("karthik.raman@peoplepulse.demo", "Karthik", "Raman", "employee", "self", "PP-1025", "Frontend Engineer", "Engineering", "Platform", "active"),
    ("vikram.nair@peoplepulse.demo", "Vikram", "Nair", "employee", "self", "PP-1027", "QA Automation Engineer", "QA", "Client Delivery", "on_leave"),
    ("ravi.nair@peoplepulse.demo", "Ravi", "Nair", "resource_manager", "organization", "PP-1030", "Resource Manager", "Delivery", "Client Delivery", "active"),
]


async def one(conn, sql: str, *args):
    return await conn.fetchval(sql, *args)


async def upsert_user(conn, email: str, first: str, last: str, roles: str, scope: str, code: str, designation: str, department: str, team: str, status: str, location_id, ids: dict):
    password_hash = hash_password(PASSWORD)
    user_id = await one(conn, "SELECT id FROM identity.users WHERE lower(email) = lower($1)", email)
    if user_id is None:
        user_id = await one(
            conn,
            "INSERT INTO identity.users (email, password_hash, full_name, status) VALUES ($1,$2,$3,'active') RETURNING id",
            email,
            password_hash,
            f"{first} {last}",
        )
    else:
        await conn.execute("UPDATE identity.users SET password_hash = $2, full_name = $3, status = 'active' WHERE id = $1", user_id, password_hash, f"{first} {last}")
    employee_id = await one(conn, "SELECT id FROM public.employees WHERE employee_code = $1 OR lower(work_email) = lower($2)", code, email)
    if employee_id is None:
        employee_id = await one(
            conn,
            """
            INSERT INTO public.employees (employee_code, user_id, first_name, last_name, preferred_name, work_email, phone, status, employment_type, department_id, designation_id, team_id, location_id, joining_date, bio)
            VALUES ($1,$2,$3,$4,$3,$5,$6,$7,'full_time',$8,$9,$10,$11,'2022-01-10',$12)
            RETURNING id
            """,
            code,
            user_id,
            first,
            last,
            email,
            "+91 90000 10000",
            status,
            ids["departments"][department],
            ids["designations"][designation],
            ids["teams"][team],
            location_id,
            f"Demo {designation} account for local PeoplePulse exploration.",
        )
    else:
        await conn.execute(
            """
            UPDATE public.employees
            SET user_id = $2, first_name = $3, last_name = $4, work_email = $5, status = $6,
                department_id = $7, designation_id = $8, team_id = $9, location_id = $10, updated_at = now()
            WHERE id = $1
            """,
            employee_id,
            user_id,
            first,
            last,
            email,
            status,
            ids["departments"][department],
            ids["designations"][designation],
            ids["teams"][team],
            location_id,
        )
    await conn.execute("UPDATE identity.users SET employee_id = $2 WHERE id = $1", user_id, employee_id)
    await conn.execute("DELETE FROM identity.user_roles WHERE user_id = $1", user_id)
    for role in roles.split(","):
        await conn.execute(
            """
            INSERT INTO identity.user_roles (user_id, role_id, scope_type)
            SELECT $1, id, $3 FROM identity.roles WHERE code = $2
            """,
            user_id,
            role.strip(),
            scope,
        )
    ids["users"][email] = user_id
    ids["employees"][code] = employee_id
    ids["by_email"][email] = employee_id


async def seed() -> None:
    conn = await asyncpg.connect(DATABASE_URL)
    try:
        async with conn.transaction():
            location_id = await one(
                conn,
                """
                INSERT INTO public.locations (name, timezone, address)
                VALUES ('Coimbatore', 'Asia/Kolkata', 'Peelamedu, Coimbatore')
                ON CONFLICT (name) DO UPDATE SET address = EXCLUDED.address
                RETURNING id
                """,
            )
            departments = {
                "Engineering": "ENG",
                "Delivery": "DEL",
                "People & HR": "HR",
                "QA": "QA",
            }
            dept_ids = {}
            for name, code in departments.items():
                dept_ids[name] = await one(
                    conn,
                    """
                    INSERT INTO public.departments (name, code)
                    VALUES ($1, $2)
                    ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name
                    RETURNING id
                    """,
                    name,
                    code,
                )
            designations = {
                "Super Admin": 8,
                "Platform Admin": 7,
                "HR Business Partner": 6,
                "Recruiter": 5,
                "Engineering Manager": 7,
                "Project Manager": 6,
                "Senior Python Engineer": 5,
                "Frontend Engineer": 4,
                "QA Automation Engineer": 4,
                "Resource Manager": 6,
            }
            desig_ids = {}
            for name, level in designations.items():
                desig_ids[name] = await one(
                    conn,
                    """
                    INSERT INTO public.designations (name, level)
                    VALUES ($1, $2)
                    ON CONFLICT (name) DO UPDATE SET level = EXCLUDED.level
                    RETURNING id
                    """,
                    name,
                    level,
                )
            teams = {
                "Leadership": "People & HR",
                "Operations": "People & HR",
                "People Operations": "People & HR",
                "Platform": "Engineering",
                "Client Delivery": "Delivery",
            }
            team_ids = {}
            for name, dept in teams.items():
                team_ids[name] = await one(
                    conn,
                    """
                    INSERT INTO public.teams (name, department_id)
                    VALUES ($1, $2)
                    ON CONFLICT (department_id, name) DO UPDATE SET name = EXCLUDED.name
                    RETURNING id
                    """,
                    name,
                    dept_ids[dept],
                )
            ids = {"departments": dept_ids, "designations": desig_ids, "teams": team_ids, "users": {}, "employees": {}, "by_email": {}}
            for row in PEOPLE:
                await upsert_user(conn, *row, location_id, ids)

            alex = ids["employees"]["PP-1002"]
            arjun = ids["employees"]["PP-1020"]
            meera = ids["employees"]["PP-1026"]
            divya = ids["employees"]["PP-1004"]
            priya = ids["employees"]["PP-1024"]
            karthik = ids["employees"]["PP-1025"]
            vikram = ids["employees"]["PP-1027"]
            managers = {
                "PP-1002": None,
                "PP-1003": alex,
                "PP-1004": alex,
                "PP-1005": divya,
                "PP-1020": alex,
                "PP-1026": alex,
                "PP-1024": arjun,
                "PP-1025": arjun,
                "PP-1027": meera,
                "PP-1030": alex,
            }
            for code, manager_id in managers.items():
                await conn.execute("UPDATE public.employees SET manager_id = $2 WHERE id = $1", ids["employees"][code], manager_id)
            await conn.execute("UPDATE public.departments SET head_employee_id = $2 WHERE id = $1", dept_ids["Engineering"], arjun)
            await conn.execute("UPDATE public.departments SET head_employee_id = $2 WHERE id = $1", dept_ids["Delivery"], meera)
            await conn.execute("UPDATE public.departments SET head_employee_id = $2 WHERE id = $1", dept_ids["People & HR"], divya)
            await conn.execute("UPDATE public.departments SET head_employee_id = $2 WHERE id = $1", dept_ids["QA"], meera)
            await conn.execute("UPDATE public.teams SET manager_employee_id = $2 WHERE id = $1", team_ids["Platform"], arjun)
            await conn.execute("UPDATE public.teams SET manager_employee_id = $2 WHERE id = $1", team_ids["Client Delivery"], meera)
            await conn.execute("UPDATE public.teams SET manager_employee_id = $2 WHERE id = $1", team_ids["People Operations"], divya)

            await conn.execute(
                """
                INSERT INTO public.employee_work_history (employee_id, title, organization, start_date, end_date, description, source)
                SELECT $1, 'Senior Python Engineer', 'Northstar Health', '2023-02-01', NULL, 'API platform and data services.', 'hr'
                WHERE NOT EXISTS (SELECT 1 FROM public.employee_work_history WHERE employee_id = $1)
                """,
                priya,
            )
            await conn.execute(
                """
                INSERT INTO public.employee_education (employee_id, institution, qualification, year_completed)
                SELECT $1, 'Anna University', 'B.E. Computer Science', 2016
                WHERE NOT EXISTS (SELECT 1 FROM public.employee_education WHERE employee_id = $1)
                """,
                priya,
            )

            skill_map = {row["name"]: row["id"] for row in await conn.fetch("SELECT id, name FROM public.skills")}

            def skill(name: str):
                return skill_map[name]

            profiles = [
                (priya, "Python", "expert", "advanced", 7, "validated", "resume_ai"),
                (priya, "FastAPI", "advanced", "advanced", 5, "pending_validation", "self"),
                (karthik, "React", "intermediate", "intermediate", 3, "validated", "self"),
                (karthik, "TypeScript", "intermediate", None, 3, "confirmed", "self"),
                (meera, "Communication", "advanced", "advanced", 8, "validated", "manager"),
                (vikram, "Playwright", "advanced", None, 4, "confirmed", "self"),
                (arjun, "Leadership", "expert", "expert", 10, "validated", "hr"),
            ]
            for employee_id, name, self_p, mgr_p, years, status, source in profiles:
                await conn.execute(
                    """
                    INSERT INTO public.employee_skills (employee_id, skill_id, self_proficiency, manager_proficiency, years_experience, employee_confirmed_years, ai_detected_years, source, validation_status, evidence)
                    VALUES ($1,$2,$3,$4,$5,$5,$5,$6,$7,$8)
                    ON CONFLICT (employee_id, skill_id) DO UPDATE SET
                        self_proficiency = EXCLUDED.self_proficiency,
                        manager_proficiency = EXCLUDED.manager_proficiency,
                        years_experience = EXCLUDED.years_experience,
                        validation_status = EXCLUDED.validation_status
                    """,
                    employee_id,
                    skill(name),
                    self_p,
                    mgr_p,
                    years,
                    source,
                    status,
                    f"{years} years on delivery work",
                )
            await conn.execute(
                """
                INSERT INTO public.learning_plans (employee_id, skill_id, title, status, notes)
                SELECT $1, $2, 'Kubernetes production operations', 'suggested', 'Gap versus current project demand'
                WHERE NOT EXISTS (SELECT 1 FROM public.learning_plans WHERE employee_id = $1 AND title = 'Kubernetes production operations')
                """,
                karthik,
                skill("Kubernetes"),
            )

            shift_id = await one(conn, "SELECT id FROM public.shifts WHERE is_default LIMIT 1")
            for employee_id in ids["employees"].values():
                await conn.execute(
                    """
                    INSERT INTO public.shift_assignments (employee_id, shift_id, effective_from)
                    SELECT $1, $2, '2026-01-01'
                    WHERE NOT EXISTS (SELECT 1 FROM public.shift_assignments WHERE employee_id = $1)
                    """,
                    employee_id,
                    shift_id,
                )

            attendance = [
                (priya, TODAY, datetime(2026, 12, 3, 3, 22, tzinfo=timezone.utc), datetime(2026, 12, 3, 12, 33, tzinfo=timezone.utc), "biometric", "present", 551),
                (karthik, TODAY, datetime(2026, 12, 3, 3, 42, tzinfo=timezone.utc), None, "system", "late", None),
                (meera, TODAY, datetime(2026, 12, 3, 3, 18, tzinfo=timezone.utc), datetime(2026, 12, 3, 12, 26, tzinfo=timezone.utc), "manual", "present", 548),
                (vikram, TODAY, None, None, "system", "leave", None),
                (karthik, date(2026, 12, 1), datetime(2026, 12, 1, 3, 10, tzinfo=timezone.utc), None, "biometric", "missing_punch", None),
            ]
            for employee_id, work_date, check_in, check_out, source, status, minutes in attendance:
                await conn.execute(
                    """
                    INSERT INTO public.attendance_records (employee_id, work_date, shift_id, check_in, check_out, source, status, worked_minutes)
                    VALUES ($1,$2,$3,$4,$5,$6,$7,$8)
                    ON CONFLICT (employee_id, work_date) DO UPDATE SET check_in = EXCLUDED.check_in, check_out = EXCLUDED.check_out, status = EXCLUDED.status, source = EXCLUDED.source
                    """,
                    employee_id,
                    work_date,
                    shift_id,
                    check_in,
                    check_out,
                    source,
                    status,
                    minutes,
                )
            await conn.execute(
                """
                INSERT INTO public.attendance_regularizations (employee_id, work_date, requested_check_in, requested_check_out, reason, status)
                SELECT $1, '2026-12-01', '2026-12-01 03:10:00+00', '2026-12-01 12:15:00+00', 'Forgot to punch out after client call', 'pending_hr'
                WHERE NOT EXISTS (SELECT 1 FROM public.attendance_regularizations WHERE employee_id = $1 AND work_date = '2026-12-01')
                """,
                karthik,
            )

            leave_types = {row["code"]: row["id"] for row in await conn.fetch("SELECT id, code FROM public.leave_types")}
            for employee_id in (priya, karthik, vikram, meera, divya, arjun):
                for code, allocated in (("annual", 18), ("sick", 8)):
                    await conn.execute(
                        """
                        INSERT INTO public.leave_balances (employee_id, leave_type_id, year, allocated, used, pending)
                        VALUES ($1,$2,2026,$3,$4,$5)
                        ON CONFLICT (employee_id, leave_type_id, year) DO UPDATE SET allocated = EXCLUDED.allocated, used = EXCLUDED.used, pending = EXCLUDED.pending
                        """,
                        employee_id,
                        leave_types[code],
                        allocated,
                        1 if employee_id == divya else 0,
                        3 if employee_id == karthik else 0,
                    )
            await conn.execute(
                "INSERT INTO public.holidays (location_id, holiday_date, name) VALUES ($1,'2026-12-25','Christmas') ON CONFLICT DO NOTHING",
                location_id,
            )
            leave_rows = [
                (karthik, "annual", date(2026, 12, 8), date(2026, 12, 10), 3, "Family visit", "pending_manager"),
                (divya, "sick", date(2026, 12, 4), date(2026, 12, 4), 1, "Fever", "approved"),
                (vikram, "annual", date(2026, 12, 1), date(2026, 12, 5), 5, "Planned leave", "approved"),
            ]
            for employee_id, code, start, end, days, reason, status in leave_rows:
                await conn.execute(
                    """
                    INSERT INTO public.leave_requests (employee_id, leave_type_id, start_date, end_date, days, reason, status)
                    SELECT $1,$2,$3,$4,$5,$6,$7
                    WHERE NOT EXISTS (SELECT 1 FROM public.leave_requests WHERE employee_id = $1 AND start_date = $3 AND leave_type_id = $2)
                    """,
                    employee_id,
                    leave_types[code],
                    start,
                    end,
                    days,
                    reason,
                    status,
                )

            clients = {
                "Northstar Health": await one(conn, "INSERT INTO delivery.clients (name, industry, status, owner_employee_id) VALUES ('Northstar Health','Healthcare','active',$1) ON CONFLICT (name) DO UPDATE SET industry = EXCLUDED.industry RETURNING id", meera),
                "Atlas Finance": await one(conn, "INSERT INTO delivery.clients (name, industry, status, owner_employee_id) VALUES ('Atlas Finance','Banking','active',$1) ON CONFLICT (name) DO UPDATE SET industry = EXCLUDED.industry RETURNING id", arjun),
                "Brightwave Retail": await one(conn, "INSERT INTO delivery.clients (name, industry, status, owner_employee_id) VALUES ('Brightwave Retail','Retail','active',$1) ON CONFLICT (name) DO UPDATE SET industry = EXCLUDED.industry RETURNING id", meera),
            }
            projects = {}
            for client, project, manager_id, status in (
                ("Northstar Health", "Data Platform Modernization", meera, "active"),
                ("Atlas Finance", "Digital Banking Platform", arjun, "active"),
                ("Brightwave Retail", "Commerce Revamp", meera, "active"),
            ):
                projects[project] = await one(
                    conn,
                    """
                    INSERT INTO delivery.projects (client_id, name, status, start_date, end_date, manager_id, description)
                    SELECT $1,$2,$3,'2026-01-15','2026-12-31',$4,$5
                    WHERE NOT EXISTS (SELECT 1 FROM delivery.projects WHERE name = $2)
                    RETURNING id
                    """,
                    clients[client],
                    project,
                    status,
                    manager_id,
                    "Delivery tracked in PeoplePulse demo data.",
                )
                if projects[project] is None:
                    projects[project] = await one(conn, "SELECT id FROM delivery.projects WHERE name = $1", project)
            for project_name, skill_name, level in (
                ("Commerce Revamp", "Python", "advanced"),
                ("Commerce Revamp", "React", "intermediate"),
                ("Commerce Revamp", "PostgreSQL", "intermediate"),
                ("Data Platform Modernization", "Python", "advanced"),
                ("Data Platform Modernization", "FastAPI", "advanced"),
                ("Data Platform Modernization", "PostgreSQL", "advanced"),
                ("Digital Banking Platform", "TypeScript", "advanced"),
                ("Digital Banking Platform", "React", "advanced"),
            ):
                skill_id = await one(conn, "SELECT id FROM public.skills WHERE name = $1", skill_name)
                await conn.execute(
                    """
                    INSERT INTO delivery.project_skill_requirements (project_id, skill_id, skill_name, min_proficiency, required)
                    SELECT $1,$2,$3,$4,true
                    WHERE NOT EXISTS (
                        SELECT 1 FROM delivery.project_skill_requirements WHERE project_id = $1 AND skill_name = $3
                    )
                    """,
                    projects[project_name],
                    skill_id,
                    skill_name,
                    level,
                )
            await conn.execute(
                """
                INSERT INTO delivery.resource_allocations (employee_id, project_id, allocation_pct, start_date, end_date, billable, status, notes)
                SELECT $1,$2,100,'2026-03-01','2026-12-31', true, 'active', 'Billable backend'
                WHERE NOT EXISTS (SELECT 1 FROM delivery.resource_allocations WHERE employee_id = $1 AND project_id = $2)
                """,
                priya,
                projects["Data Platform Modernization"],
            )
            await conn.execute(
                """
                INSERT INTO delivery.resource_allocations (employee_id, project_id, allocation_pct, start_date, end_date, billable, status, notes)
                SELECT $1,$2,50,'2026-06-01','2026-12-31', true, 'active', 'Shared frontend'
                WHERE NOT EXISTS (SELECT 1 FROM delivery.resource_allocations WHERE employee_id = $1 AND project_id = $2)
                """,
                karthik,
                projects["Digital Banking Platform"],
            )
            await conn.execute(
                """
                INSERT INTO delivery.resource_allocations (employee_id, project_id, allocation_pct, start_date, end_date, billable, status, notes)
                SELECT $1,$2,80,'2026-12-08','2027-03-31', true, 'proposed', 'Needs resource manager confirmation'
                WHERE NOT EXISTS (SELECT 1 FROM delivery.resource_allocations WHERE employee_id = $1 AND project_id = $2 AND status = 'proposed')
                """,
                karthik,
                projects["Commerce Revamp"],
            )
            await conn.execute(
                "INSERT INTO delivery.resource_availability (employee_id, available_from, available_pct, notes) VALUES ($1, CURRENT_DATE, 100, 'On bench') ON CONFLICT (employee_id) DO UPDATE SET available_pct = 100, notes = EXCLUDED.notes",
                vikram,
            )
            await conn.execute(
                """
                INSERT INTO delivery.backup_resource_mappings (employee_id, backup_employee_id, project_id, notes)
                SELECT $1,$2,$3,'Backup for Python delivery'
                WHERE NOT EXISTS (SELECT 1 FROM delivery.backup_resource_mappings WHERE employee_id = $1 AND backup_employee_id = $2)
                """,
                priya,
                karthik,
                projects["Data Platform Modernization"],
            )

            docs = [
                ("Employee Handbook v3", "HR", "Annual leave is 18 days. Manager approval is required. HR reviews exceptions over 5 days."),
                ("Engineering Standards", "Engineering", "Python services use FastAPI, PostgreSQL, and explicit SQL. Do not treat AI output as verified."),
                ("Recruitment SOP", "HR", "Job descriptions stay drafts until HR approval. Match scores are not hiring decisions."),
            ]
            for title, category, text in docs:
                document_id = await one(
                    conn,
                    """
                    INSERT INTO knowledge.documents (title, category, owner_id, status, access_scope)
                    SELECT $1,$2,$3,'approved','organization'
                    WHERE NOT EXISTS (SELECT 1 FROM knowledge.documents WHERE title = $1)
                    RETURNING id
                    """,
                    title,
                    category,
                    ids["users"]["divya.kumar@peoplepulse.demo"],
                )
                if document_id is None:
                    document_id = await one(conn, "SELECT id FROM knowledge.documents WHERE title = $1", title)
                version_id = await one(
                    conn,
                    """
                    INSERT INTO knowledge.document_versions (document_id, version_no, file_name, content_type, extracted_text, created_by)
                    SELECT $1, 1, $2, 'text/plain', $3, $4
                    WHERE NOT EXISTS (SELECT 1 FROM knowledge.document_versions WHERE document_id = $1 AND version_no = 1)
                    RETURNING id
                    """,
                    document_id,
                    title + ".txt",
                    text,
                    ids["users"]["divya.kumar@peoplepulse.demo"],
                )
                if version_id is None:
                    version_id = await one(conn, "SELECT id FROM knowledge.document_versions WHERE document_id = $1 AND version_no = 1", document_id)
                await conn.execute(
                    """
                    INSERT INTO knowledge.chunks (document_version_id, chunk_index, content, token_estimate)
                    VALUES ($1, 0, $2, 80)
                    ON CONFLICT (document_version_id, chunk_index) DO UPDATE SET content = EXCLUDED.content
                    """,
                    version_id,
                    text,
                )
                await conn.execute(
                    """
                    INSERT INTO knowledge.processing_jobs (document_version_id, status, embedding_model, finished_at)
                    SELECT $1, 'indexed_fts', 'none', now()
                    WHERE NOT EXISTS (SELECT 1 FROM knowledge.processing_jobs WHERE document_version_id = $1)
                    """,
                    version_id,
                )

            leave_id = await one(conn, "SELECT id FROM public.leave_requests WHERE employee_id = $1 ORDER BY created_at DESC LIMIT 1", karthik)
            leave_wf = await one(conn, "SELECT id FROM public.approval_workflows WHERE code = 'leave_request'")
            alloc_id = await one(conn, "SELECT id FROM delivery.resource_allocations WHERE status = 'proposed' LIMIT 1")
            alloc_wf = await one(conn, "SELECT id FROM public.approval_workflows WHERE code = 'resource_allocation'")
            skill_row = await one(conn, "SELECT id FROM public.employee_skills WHERE employee_id = $1 AND validation_status = 'pending_validation' LIMIT 1", priya)
            skill_wf = await one(conn, "SELECT id FROM public.approval_workflows WHERE code = 'skill_validation'")
            if leave_id and leave_wf:
                await conn.execute(
                    """
                    INSERT INTO public.approval_requests (workflow_id, module, entity_type, entity_id, requester_id, requester_employee_id, status, payload)
                    SELECT $1,'leave','leave_request',$2,$3,$4,'pending','{"days":3}'::jsonb
                    WHERE NOT EXISTS (SELECT 1 FROM public.approval_requests WHERE entity_id = $2)
                    """,
                    leave_wf,
                    leave_id,
                    ids["users"]["karthik.raman@peoplepulse.demo"],
                    karthik,
                )
            if alloc_id and alloc_wf:
                await conn.execute(
                    """
                    INSERT INTO public.approval_requests (workflow_id, module, entity_type, entity_id, requester_id, requester_employee_id, status, payload)
                    SELECT $1,'resource','resource_allocation',$2,$3,$4,'pending','{"allocation_pct":80}'::jsonb
                    WHERE NOT EXISTS (SELECT 1 FROM public.approval_requests WHERE entity_id = $2)
                    """,
                    alloc_wf,
                    alloc_id,
                    ids["users"]["meera.iyer@peoplepulse.demo"],
                    meera,
                )
            if skill_row and skill_wf:
                await conn.execute(
                    """
                    INSERT INTO public.approval_requests (workflow_id, module, entity_type, entity_id, requester_id, requester_employee_id, status, payload)
                    SELECT $1,'skills','employee_skill',$2,$3,$4,'pending','{"skill":"FastAPI"}'::jsonb
                    WHERE NOT EXISTS (SELECT 1 FROM public.approval_requests WHERE entity_id = $2)
                    """,
                    skill_wf,
                    skill_row,
                    ids["users"]["priya.sharma@peoplepulse.demo"],
                    priya,
                )

            for email, title, body, category in (
                ("meera.iyer@peoplepulse.demo", "Leave request needs review", "Karthik Raman requested annual leave 08–10 Dec.", "leave"),
                ("arjun.kumar@peoplepulse.demo", "Skill validation pending", "Priya Sharma requested FastAPI proficiency validation.", "skills"),
                ("ravi.nair@peoplepulse.demo", "Allocation proposed", "Commerce Revamp needs confirmation for Karthik Raman at 80%.", "resource"),
            ):
                await conn.execute(
                    """
                    INSERT INTO public.notifications (user_id, title, body, category)
                    SELECT $1,$2,$3,$4
                    WHERE NOT EXISTS (SELECT 1 FROM public.notifications WHERE user_id = $1 AND title = $2)
                    """,
                    ids["users"][email],
                    title,
                    body,
                    category,
                )

            await conn.execute(
                """
                INSERT INTO public.audit_events (actor_id, actor_type, action, entity_type, entity_id, metadata)
                SELECT $1,'user','auth.login','user',$1,'{"source":"demo-seed"}'::jsonb
                WHERE NOT EXISTS (SELECT 1 FROM public.audit_events WHERE actor_id = $1 AND action = 'auth.login')
                """,
                ids["users"]["alex.morgan@peoplepulse.demo"],
            )
            await conn.execute(
                """
                INSERT INTO public.audit_events (actor_id, actor_type, action, entity_type, metadata)
                SELECT $1,'user','leave.approved','leave_request','{"employee":"Divya Kumar"}'::jsonb
                WHERE NOT EXISTS (SELECT 1 FROM public.audit_events WHERE action = 'leave.approved')
                """,
                ids["users"]["meera.iyer@peoplepulse.demo"],
            )
            await conn.execute(
                """
                INSERT INTO ai.agent_execution_runs (agent_code, agent_version, prompt_version, user_id, status, provider, model_name, request_text, response_text, duration_ms)
                SELECT 'recruitment', 1, 1, $1, 'completed', 'mock', 'template', 'Summarize recruitment pipeline', 'No open requisitions are seeded. Create a job, attach candidates, and schedule interviews from Talent Acquisition.', 42
                WHERE NOT EXISTS (SELECT 1 FROM ai.agent_execution_runs WHERE request_text = 'Summarize recruitment pipeline')
                """,
                ids["users"]["kavya.menon@peoplepulse.demo"],
            )
            await conn.execute("UPDATE public.organization_settings SET name = 'PeoplePulse', timezone = 'Asia/Kolkata', currency = 'INR' WHERE id = 1")
        print("Demo data is ready. Shared password: ChangeMeNow!123")
        for email, first, last, roles, *_rest in PEOPLE:
            print(f"  {email:40} {roles}")
    finally:
        await conn.close()


if __name__ == "__main__":
    asyncio.run(seed())
