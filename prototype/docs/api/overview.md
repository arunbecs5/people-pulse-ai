# API overview

The browser calls the API gateway at `/api/v1`. Each service publishes OpenAPI at `/docs` on its own process. The gateway forwards the path and the caller bearer token. Errors use:

```json
{"error": {"code": "forbidden", "message": "You do not have permission for this action", "trace_id": "..."}}
```

List responses are either an array or `{ "items", "total", "page", "page_size" }`.

| Area | Methods and paths |
|---|---|
| Auth | `POST /auth/login`, `POST /auth/refresh`, `POST /auth/logout`, `GET /auth/me` |
| Users | `GET/POST /users`, `PATCH /users/{id}`, `PUT /users/{id}/roles`, `GET/POST /roles`, `PUT /roles/{id}/permissions`, `GET /permissions` |
| Organization | `GET/POST /departments`, `/teams`, `/locations`, `/designations`, `GET /organization/chart`, `GET/PUT /settings/organization` |
| Approvals | `GET /approval-workflows`, `GET /approvals`, `POST /approvals/{id}/decision` |
| Employees | `GET /employees`, `POST /employees`, `GET/PATCH /employees/me`, `GET/PATCH /employees/{id}`, `POST /employees/me/resume`, `GET /employees/me/resumes`, `GET /resume-jobs/{id}`, `POST /employees/me/resume-reviews` |
| Attendance | `GET /attendance`, `POST /attendance/check-in`, `POST /attendance/check-out`, `POST /attendance/import`, `GET/POST /shifts`, `GET/POST /attendance/regularizations`, `POST /attendance/regularizations/{id}/decision` |
| Leave | `GET/POST /leave/types`, `GET /leave/balances`, `GET/POST /leave/requests`, `POST /leave/requests/{id}/cancel`, `POST /leave/requests/{id}/decision`, `GET/POST /holidays` |
| Skills | `GET/POST /skills`, `GET /skills/profiles`, `POST /skills/employee-skills`, `GET /skills/matrix`, `GET /skills/gaps`, `POST /skills/employee-skills/{id}/decision`, `GET/POST /learning-plans` |
| Jobs | `GET/POST /jobs`, `GET /jobs/{id}`, `POST /jobs/{id}/descriptions/generate`, `PUT /jobs/{id}/descriptions`, `POST /jobs/{id}/submit`, `POST /jobs/{id}/decision`, `POST /jobs/{id}/publish` |
| Candidates | `GET/POST /candidates`, `GET /candidates/{id}`, `POST /candidates/{id}/resumes`, `POST /candidates/resumes/bulk`, `POST /candidates/{id}/extractions/{profileId}/confirm`, `POST /applications/{id}/match`, `GET /recruitment/pipeline` |
| Interviews | `GET/POST /interview-workflows`, `GET/POST /interviews`, `POST /interviews/{id}/feedback`, `GET /interviews/{id}/feedback`, `POST /interviews/{id}/decision`, `POST /interviews/question-suggestions` |
| Offers | `GET/POST /offers`, `POST /offers/{id}/decision`, `POST /offers/{id}/send`, `POST /offers/{id}/response`, `GET /onboarding-tasks`, `POST /onboarding-tasks/{id}/complete` |
| Delivery | `GET/POST /clients`, `GET /clients/{id}`, `POST /contracts`, `GET/POST /projects`, `GET /projects/{id}` |
| Resources | `GET/POST /allocations`, `POST /allocations/{id}/decision`, `GET /resources/search`, `GET /utilization/summary`, `POST /utilization/recalculate`, `GET /utilization/forecast`, `POST /backups` |
| Knowledge | `GET/POST /knowledge/documents`, `POST /knowledge/documents/{id}/approve`, `POST /knowledge/documents/{id}/reindex`, `POST /knowledge/query` |
| Agents | `GET /ai/provider`, `GET /agents`, `GET/PATCH /agents/{code}`, `POST /agents/{code}/rollback`, `POST /agents/execute`, `POST /agents/confirm`, `GET /agent-runs`, `GET /agent-runs/{id}` |
| Notifications and audit | `GET /notifications`, `POST /notifications/{id}/read`, `GET /audit-events` |
| Overview | `GET /dashboard/overview` on the gateway |

Publishing a job returns conflict unless the description is approved. Match responses include `hiring_decision: null`. Offer compensation is removed from the payload without `offer.compensation.read`.
