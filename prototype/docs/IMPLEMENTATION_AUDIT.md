# Implementation audit

Inspected and updated 3 December 2026. Flyway is at **V13**. Files V1–V12 were not edited. There is no earlier foreign V1–V8; those files in this repo are the baseline.

The HTML prototype is `index.html`. The running product is `apps/web` plus sixteen FastAPI services.

Document intelligence lives in **knowledge-service**. Training, model registry, and MCP live in **ai-orchestration-service**. Those are not extra microservices.

## What works

- Monorepo with `apps/web`, `services/*`, `packages/*`, Flyway, Compose, Helm.
- JWT auth, RBAC, refresh cookies, record-scope filters.
- Employees, org, attendance, leave, skills catalogue, employee skills, approvals.
- Jobs, JD generate (Ollama JSON or labeled mock), candidates, match `rules-v1`, interviews, offers.
- Resume schema and async parse workers (heuristic extract + catalogue mapping).
- Clients, projects, proposed allocations, utilization from allocation dates.
- Knowledge documents, FTS, optional pgvector embeddings, stored summaries, file upload.
- Skill gap matrix versus project requirements.
- Resource match against project skills and availability.
- Agent registry, orchestration dispatcher, tool calls through the gateway with the caller token.
- Model registry, MCP adapters, training/evaluation jobs with honest `fine_tune=unsupported`.
- Aurora login/hero/AI treatments, crystal-glass dialogs, larger readable type.
- Demo seed and role logins.

## Remaining gaps

- No SSE streaming in the AI workspace.
- Full component library still incomplete (drawer, stepper, charts as dedicated widgets).
- OCR/ClamAV/SMTP/biometric/calendar remain adapters.
- Live GitLab/Redmine MCP needs URL + secret_ref.
- Fine-tuning has no trainer in this environment and must not report success.
- Compose currently runs `LLM_PROVIDER=mock` unless overridden; Ollama is reachable but models are not auto-pulled.

See `docs/FEATURE_COMPLETION_MATRIX.md`.
