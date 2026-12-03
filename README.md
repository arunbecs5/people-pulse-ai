# PeoplePulse

PeoplePulse is a working HRMS, recruitment, resource management, and AI-agent platform. The HireAI / Xooper navigation and visual language come from `index.html`. The running product is the React app in `apps/web` and the FastAPI services behind the API gateway.

This repository did not contain an earlier API, UI codebase, or Flyway history. `database/migrations` V1–V18 is the schema: HRMS tables are in `public`, recruitment tables are in `recruitment`, and later domains use their own schemas. **Do not rewrite Flyway V1–V8.**

## Run with Docker

From this folder (`prototype/`):

```bash
copy .env.example .env
docker compose --profile hiring up --build -d
python database/seed/seed_demo.py
docker compose exec ollama ollama pull gemma3:4b
```

On macOS or Linux, use `cp .env.example .env` instead of `copy`.

Then open:

- App: http://localhost:5173
- API gateway: http://localhost:8080
- Gateway health: http://localhost:8080/health

Domain APIs are grouped into a few containers instead of one process per module. Core always starts Postgres, Redis, Flyway, **platform-service** (identity, org, notifications, audit), **people-service** (employees, attendance, leave, skills), the API gateway, and the nginx frontend.

```bash
docker compose --profile hiring up -d
docker compose --profile other up -d
docker compose --profile all up -d
```

| Profile | Extra containers |
|---|---|
| *(none / core)* | postgres, redis, flyway, platform-service, people-service, api-gateway, web |
| `hiring` | hiring-service, intelligence-service, Ollama |
| `other` | delivery-service, intelligence-service, Qdrant, Ollama |
| `all` | hiring + delivery + intelligence + Qdrant + Ollama |

The gateway returns `503` for a path whose service is not running. First build downloads base images and installs Python dependencies in each service image, so it can take several minutes.

Useful commands:

```bash
docker compose ps
docker compose logs -f api-gateway web platform-service people-service
docker compose down
```

To keep data but stop containers: `docker compose stop`. To rebuild one service: `docker compose --profile hiring up --build -d web`.

The hiring profile starts Ollama and Compose sets `LLM_PROVIDER=ollama` (a host `LLM_PROVIDER=mock` must not override this). Pull the JD model once:

```bash
docker compose --profile hiring up -d ollama
docker compose exec ollama ollama pull gemma3:4b
```

Embeddings for knowledge search also need `nomic-embed-text` and the `other` profile.

### Default login

The identity service creates the bootstrap super admin on startup from `ADMIN_EMAIL` and `ADMIN_PASSWORD`. Load the local demo people and module records with:

```bash
python database/seed/seed_demo.py
```

Every local demo account uses the same password: **`ChangeMeNow!123`**.

| Email | Role | What you should see |
|---|---|---|
| `admin@peoplepulse.local` | Super Admin | Every module, including users, agents, integrations, and settings |
| `alex.morgan@peoplepulse.demo` | Super Admin | Same access, with a named employee profile |
| `nisha.rao@peoplepulse.demo` | Admin | Administration except role and agent configuration |
| `divya.kumar@peoplepulse.demo` | HR | People, leave, jobs, candidates, offers, and approvals |
| `kavya.menon@peoplepulse.demo` | Recruiter | Jobs, candidates, interviews, and AI workspace |
| `arjun.kumar@peoplepulse.demo` | Hiring Manager / Manager | Team directory, jobs to approve, interviews, and offers |
| `meera.iyer@peoplepulse.demo` | Manager / Project Manager | Team attendance, leave approvals, clients, and projects |
| `priya.sharma@peoplepulse.demo` | Employee / Interviewer | Self-service plus assigned interviews |
| `karthik.raman@peoplepulse.demo` | Employee | Own profile, attendance, leave, and skills |
| `vikram.nair@peoplepulse.demo` | Employee | Self-service while status is on leave |
| `ravi.nair@peoplepulse.demo` | Resource Manager | Allocations, utilization, and project staffing |

The sign-in page lists these accounts. Click one to fill the form. Navigation is filtered by permissions, so an employee does not see Candidates or Users & RBAC.

`ADMIN_EMAIL` and `ADMIN_PASSWORD` defaults are in `.env.example` and `docker-compose.yml`. Change them and `JWT_SECRET` before using a shared machine. If `ADMIN_PASSWORD` is empty, no bootstrap admin is created. Copy `.env.example` to `.env` to override them.

The gateway is http://localhost:8080. Service OpenAPI is at `/docs` on each process.

Pull a local model before expecting live generation:

```bash
docker compose exec ollama ollama pull gemma3:4b
docker compose exec ollama ollama pull nomic-embed-text
```

`LLM_PROVIDER=mock` returns labeled templates and does not call Ollama. Check `GET /api/v1/ai/provider` for what is actually installed.

JD Generation Agent chat uses **Answer / Details / Note**. The job-description preview uses **About the role**, **Key responsibilities**, **Required qualifications**, **Preferred skills**, and **What success looks like**. The first Gemma draft on CPU can take 1–4 minutes.

## Tests

```bash
pip install -r requirements.txt
pytest
cd apps/web && npm install && npm test && npm run build
```

## Layout

- `apps/web` — React, TypeScript, Vite, Tailwind, Zustand, TanStack Query, React Hook Form, Zod
- `services/platform-service`, `people-service`, `hiring-service`, `delivery-service`, `intelligence-service` — grouped FastAPI containers
- `services/*-service` — route modules loaded by those groups
- `packages/*` — auth, authorization, database access, messaging, AI helpers, agent contracts
- `database/migrations` — Flyway
- `docs` — architecture, ownership, schema, RBAC, agents, API, deployment
- `infrastructure/helm/peoplepulse` — Kubernetes manifests

Read `docs/deployment/local.md` for probes, secrets, and integrations that are adapters rather than live vendors.

## Product rules that the API enforces

- A generated job description is a draft. Publishing requires an approved workflow and `recruitment.job.publish`.
- Match scores explain evidence and do not hire, reject, or advance anyone.
- Interview questions are suggestions. People submit feedback and decisions.
- Employee resume parsing creates suggestions. Confirming them does not replace manager-validated proficiency, and AI-detected years are not a proficiency rating.
- Resource allocations are created as `proposed` until someone with `resource.approve` confirms them.
- Agents call domain APIs with the signed-in user's token. They cannot use a stronger identity.

## Current limits

Email, calendar, payroll, and biometric products are configuration records plus the attendance import API. In-app notifications are delivered from the outbox. OCR and ClamAV run only when those programs are configured. Knowledge search uses full text when the embedding model is absent, and the response says it is extractive. The Helm chart is a deployable starting point; you still need to publish images and create the database secret.
