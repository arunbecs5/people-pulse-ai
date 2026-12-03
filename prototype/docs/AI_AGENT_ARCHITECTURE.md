# AI agent architecture

Request flow: user message → intent rules → agent registry row → role allowlist → tool allowlist → domain API with caller token → Pydantic/JSON result → optional ActionPlan confirm → audit + `ai.agent_execution_runs`.

Specialist agents are modules in `services/ai-orchestration-service` (dispatcher in `app/engine.py`). Registry rows exist for hr, manager, recruitment, jd_generation, candidate_resume, candidate_matching, interview, resource, attendance, leave, skill_mapping, employee_resume, knowledge, admin.

Writes that would change hiring, compensation, publication, leave exceptions, proficiency, or allocations are not executed by the agent. The UI must use the domain screens.

MCP servers are configuration records plus a JSON-RPC client. Credentials are `secret_ref` or environment, never plaintext database secrets. Disconnected servers report `not_configured` or `unreachable`.

Prompt versions append; rollback inserts a new version.
