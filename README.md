# PeoplePulse

PeoplePulse is a working HRMS, talent-acquisition, resource-management, and AI-agent prototype. Recruiters, HR, managers, and employees use one HireAI-styled web app. Domain APIs stay behind a gateway. Agents use the signed-in user's token and never hire, publish, or allocate on their own.

The runnable codebase is in [`prototype`](./prototype).

| | |
|---|---|
| App | http://localhost:5173 |
| API gateway | http://localhost:8080 |
| Gateway health | http://localhost:8080/health |
| LLM | local Ollama `gemma3:4b` (no cloud LLM) |

## Features

- **HRMS** — employees, attendance, leave, skills, organization, approvals, audit
- **Talent acquisition** — job cards, conversational JD generation with a live preview, talent pool, interviews, human feedback, offers, onboarding
- **Delivery** — clients, projects, resource search, utilization
- **AI** — specialist agents, knowledge search, resume parse, match scores (advisory only), local Gemma drafts

Product rules the API enforces:

- A generated job description is a **draft**. Publishing needs an approved workflow and `recruitment.job.publish`.
- Match scores explain evidence. They do not hire, reject, or advance anyone.
- Interviews are conducted by people. The agent only prepares questions or a confirmation plan.
- Resume extraction is a suggestion. It does not overwrite manager-validated proficiency.
- Resource allocations stay `proposed` until someone with `resource.approve` confirms them.

## Quick start

```bash
git clone https://github.com/arunbecs5/people-pulse-ai.git
cd people-pulse-ai/prototype
cp .env.example .env          # Windows: copy .env.example .env
docker compose --profile hiring up --build -d
python database/seed/seed_demo.py
docker compose exec ollama ollama pull gemma3:4b
```

Open http://localhost:5173 and sign in. First image build takes several minutes. The first Gemma JD on CPU can take 1–4 minutes; later drafts are faster while the model stays loaded.

### Compose profiles

Core always starts: Postgres, Redis, Flyway, identity, organization, notifications, audit, API gateway, nginx frontend.

| Profile | Extra services |
|---|---|
| `employee` | employee, attendance, leave, skills |
| `hiring` | recruitment, interview, onboarding, employee, AI orchestration, Ollama |
| `other` | clients, resources, knowledge, Qdrant, Ollama, AI orchestration |
| `all` | every domain group |

```bash
docker compose --profile employee up -d
docker compose --profile hiring up -d
docker compose --profile other up -d
docker compose --profile all up -d
```

The gateway returns **503** for a path whose service is not running.

```bash
docker compose ps
docker compose logs -f api-gateway web recruitment-service ai-orchestration-service
docker compose down
```

## Default logins

Every demo account uses **`ChangeMeNow!123`**. The sign-in page can fill the form when you click an account.

| Email | Role |
|---|---|
| `admin@peoplepulse.local` | Super Admin |
| `alex.morgan@peoplepulse.demo` | Super Admin |
| `nisha.rao@peoplepulse.demo` | Admin |
| `divya.kumar@peoplepulse.demo` | HR |
| `kavya.menon@peoplepulse.demo` | Recruiter |
| `arjun.kumar@peoplepulse.demo` | Hiring Manager / Manager |
| `meera.iyer@peoplepulse.demo` | Manager / Project Manager |
| `priya.sharma@peoplepulse.demo` | Employee / Interviewer |
| `karthik.raman@peoplepulse.demo` | Employee |
| `vikram.nair@peoplepulse.demo` | Employee (on leave) |
| `ravi.nair@peoplepulse.demo` | Resource Manager |

Change `ADMIN_EMAIL`, `ADMIN_PASSWORD`, `JWT_SECRET`, and `POSTGRES_PASSWORD` in `.env` before sharing a machine. `.env` is not committed.

## Local LLM

Hiring Compose pins `LLM_PROVIDER=ollama` and `OLLAMA_MODEL=gemma3:4b` so a host `LLM_PROVIDER=mock` cannot silently switch drafts back to templates.

```bash
docker compose --profile hiring up -d ollama
docker compose exec ollama ollama pull gemma3:4b
docker compose exec ollama ollama pull nomic-embed-text   # knowledge embeddings; needs profile `other`
```

Check what is actually installed: `GET /api/v1/ai/provider`.

JD Generation Agent replies use **Answer / Details / Note**. The preview uses **About the role**, **Key responsibilities**, **Required qualifications**, **Preferred skills**, and **What success looks like**. `LLM_PROVIDER=mock` returns labeled templates only.

## Architecture

```text
Browser (React, HireAI theme)
  -> API Gateway (JWT passthrough, correlation, rate limit, routing)
      -> FastAPI domain services (asyncpg, no SQLAlchemy)
          -> PostgreSQL 16 + Flyway (V1–V18)
          -> Redis
          -> local uploads
AI orchestration -> domain HTTP APIs with the caller's token
Ollama (optional) -> local generate / embed
Qdrant (optional) -> knowledge vectors; PostgreSQL remains ACL source of truth
```

Flyway **V1–V8** are the HRMS baseline and must stay as-is. Later versions add resume intelligence, agents, knowledge, and JD draft tools.

## Layout (`prototype/`)

| Path | What it is |
|---|---|
| `apps/web` | React, TypeScript, Vite, Tailwind, Zustand, TanStack Query |
| `services/*` | Independently runnable FastAPI services |
| `packages/*` | Auth, RBAC, DB pool, AI helpers, agent contracts |
| `database/migrations` | Flyway SQL |
| `database/seed` | Demo people and module data |
| `docs` | Architecture, RBAC, APIs, workflows |
| `infrastructure/helm/peoplepulse` | Starting Kubernetes chart |
| `index.html` | Original HireAI / Xooper visual reference |
| `docker-compose.yml` | Core + profiles |

## Tests

From `prototype/`:

```bash
pip install -r requirements.txt
pytest
cd apps/web && npm install && npm test && npm run build
```

## Current limits

Email, calendar, payroll, and biometric products are configuration records plus the attendance import API. In-app notifications come from the outbox. OCR and ClamAV run only when those programs are configured. Knowledge search uses full text when the embedding model is absent. Fine-tuning jobs finish as `unsupported`. The Helm chart still needs published images and a database secret.

More detail: [`prototype/docs`](./prototype/docs), especially [local deployment](./prototype/docs/deployment/local.md) and [architecture](./prototype/docs/architecture/overview.md).
