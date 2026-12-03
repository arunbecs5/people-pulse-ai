# Database design

Baseline: Flyway **V1–V12** (do not edit applied files). **V13** adds document summaries, MCP servers, model registry, training datasets/jobs/artifacts, and extra permissions.

Schemas: `identity`, `public` (HRMS + approvals + audit), `recruitment`, `resume`, `delivery`, `knowledge`, `ai`.

Master employees, users, departments, and skills are not duplicated. Recruitment FKs point at `public.employees` and `public.skills`.

See `docs/database/schema.md` and `docs/database/er.md`.
