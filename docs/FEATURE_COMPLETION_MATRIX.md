# Feature completion matrix

A row is **Complete** only when UI, API, persistence, authorization, background work (if any), errors, and tests exist.

| Feature | Prototype | React | Backend | Status |
|---|---|---|---|---|
| Login | Present | Present | Present | Complete |
| Overview dashboard | Present | Present | Present | Partial — live KPIs; charts remain thin |
| AI Workspace | Present | Present | Present | Partial — auto-routing, natural-language replies, role prompts, confirmable leave/regularization plans; no SSE streaming |
| Employee directory | Present | Present | Present | Complete for list/scope |
| Employee workspace | Present | Present | Present | Partial — dashboard, profile, resume upload, confirm/reject extracted skills, notifications |
| Attendance | Present | Present | Present | Partial — check-in/out, regularization request + decision; calendar UI thin |
| Leave & regularization | Present | Present | Present | Partial — request, cancel, approve/reject, AI preview+confirm |
| Skills & learning | Present | Present | Present | Partial — catalogue + profiles |
| Skill gap analysis | Missing in prototype tables | Present | Present | Partial — project/employee matrix + coverage; charts are KPI cards |
| Teams & organization | Present | Present | Present | Partial — manager team dashboard with pending leave/regularization counts |
| Jobs & requisitions | Present | Present | Present | Partial — list, detail tabs, submit/approve/publish, JD editor |
| AI JD generation | Present | Present | Present | Partial — Ollama JSON or labeled mock; not auto-published |
| Candidates | Present | Present | Present | Partial — create, detail, resume review, associate with jobs, stage changes |
| Resume parsing | Implied | Present | Present | Partial — async worker; OCR adapter only |
| Candidate matching | Implied | Present | Present | Partial — `rules-v1` scores, never a hiring decision |
| Interview workflows | Present | Present | Present | Partial |
| Interviews & scorecards | Present | Present | Present | Partial — schedule, feedback, human decision, cancel |
| Offers & onboarding | Present | Present | Present | Partial — create, approve, release, accept/decline, convert accepted offer to employee |
| Clients & projects | Present | Present | Present | Partial |
| Resource management | Present | Present | Present | Partial — propose/confirm + project match |
| Utilization & forecast | Present | Present | Present | Partial — allocation horizon, not ML |
| Knowledge base | Present | Present | Present | Partial — FTS always; Qdrant vectors when configured; ACL revalidated in PostgreSQL |
| Document intelligence / summarization | Missing | Present | Present | Partial — upload, status, stored summaries, follow-up query |
| Training pipelines | Missing | Present | Present | Partial — jobs/datasets; `fine_tune` is unsupported without an adapter |
| Model management | Missing | Present | Present | Partial — registry + health test, no auto-pull |
| MCP integrations | Missing | Present | Present | Partial — GitLab/Redmine adapters, honest not_configured |
| AI Agents | Present | Present | Present | Partial — registry + dispatcher + tool allowlists |
| Agent runs | Implied | Present | Present | Partial — history + tool logs |
| Policies & approvals | Present | Present | Present | Partial |
| Users & RBAC | Present | Present | Present | Partial |
| Integrations | Present | Present | Adapter records | Partial — secrets are references |
| Audit trail | Present | Present | Present | Partial |
| Settings | Present | Present | Present | Partial |
| Aurora / crystal-glass | Present | Present | n/a | Partial — login, dashboard hero, AI, glass dialogs; data screens stay white |
| Dark mode | Present | Present | n/a | Partial |

## Honest adapters (not simulated success)

- Live GitLab/Redmine MCP until URL + `secret_ref` environment values exist.
- OCR/ClamAV/SMTP/biometric/calendar vendors until binaries or secrets exist.
- LLM fine-tuning. Jobs of type `fine_tune` finish as `unsupported`.
- Streaming token UI. Agent replies are request/response, not SSE.
