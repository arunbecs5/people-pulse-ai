# API design

Gateway prefixes `/api/v1/*` to domain services. Agents call the same gateway with the caller bearer token.

Illustrative groups (see OpenAPI on each service and `docs/api/overview.md`):

- Identity: `/auth`, `/users`, `/roles`, `/permissions`
- People: `/employees`, `/employees/me`, `/manager/team`, `/attendance`, `/leave`, `/skills`
- Talent: `/jobs`, `/jobs/{id}`, `/candidates`, `/applications/{id}/stage`, `/applications/{id}/match`, `/interviews`, `/offers`, `/offers/{id}/convert-to-employee`, `/onboarding-tasks`
- Delivery: `/clients`, `/projects`, `/allocations`, `/resources`, `/utilization`
- Knowledge: `/knowledge/documents`, `/knowledge/query`, `/knowledge/status`
- AI: `/agents/execute`, `/agents/confirm`, `/agent-runs`, `/models`, `/training`

Errors are `{ "error": { "code", "message" } }`. Pagination uses `{ items, total, page, page_size }` where lists are large.
