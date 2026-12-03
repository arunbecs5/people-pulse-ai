# Database

Flyway migrations live in `database/migrations` and run in version order against PostgreSQL 16 (`pgvector/pgvector`).

This repository did not contain an earlier Flyway history. `V1` through `V12` are the baseline. Do not renumber or edit a migration after it has been applied. Add `V13` and upward for later changes.

| Version | Contents |
|---|---|
| V1 | Identity, RBAC, refresh tokens |
| V2 | Organization and employees |
| V3 | Attendance and leave |
| V4 | Skills catalogue and employee skills |
| V5 | Approvals, notifications, audit, outbox, integrations, settings |
| V6 | Recruitment requisitions, candidates, descriptions |
| V7 | Interviews, offers, onboarding |
| V8 | Clients, projects, allocations, utilization |
| V9 | Resume intelligence |
| V10 | Knowledge base and pgvector |
| V11 | Agent registry and execution history |
| V12 | Reference seed: roles, permissions, skills, leave types, workflows, agents |

`database/seed/demo.sql` is optional fictional data for local exploration. It is not part of Flyway.

Service roles and grants are in `infrastructure/scripts/create-roles.sql`. Local Compose can use the migration owner role. Production should run the grants script with passwords injected from a secret store, not from Git.

## Local commands

```bash
docker compose up -d postgres
docker compose run --rm flyway

Domain services are Compose profiles (`employee`, `hiring`, `other`, `all`). Postgres and Flyway stay in core and start without a profile.
```

Connection defaults are in `.env.example`.

## Backup

```bash
pg_dump -Fc -d peoplepulse -f peoplepulse.dump
pg_restore -d peoplepulse --clean --if-exists peoplepulse.dump
```

Take a dump before applying migrations in a shared environment. If a migration fails after it has written objects, fix forward with a new version or restore the dump. Do not change the checksum of an applied file.
