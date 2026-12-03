# Service ownership and communication

Services communicate over HTTP and Redis events. A service does not write another service’s tables. Shared PostgreSQL is a deployment choice, not shared ownership. Grants are table-level and are applied by `infrastructure/scripts/create-roles.sql`.

| Service | Schema / tables | Reads elsewhere | Calls |
|---|---|---|---|
| API Gateway | none | none | All services |
| Identity | `identity.*` | none | none |
| Organization | departments, teams, locations, designations, approval workflow definitions, organization settings | `SELECT` employees, approval requests | Domain decision routes with the caller token |
| Employee | employees, documents, work history, education, certifications, projects | `SELECT` org tables, `identity` user id only as a stored reference | Identity invite, forwards caller token |
| Attendance | shifts, assignments, records, punches, regularizations | `SELECT` employees | Writes own approval rows |
| Leave | leave types, policies, balances, requests, holidays | `SELECT` employees | Writes own approval rows |
| Skills | skills, aliases, employee skills, history, learning plans | `SELECT` employees | Writes validation approval rows |
| Recruitment | `recruitment` jobs, candidates, applications, timeline, notes, match scores | `SELECT` departments, employees, skills | Resume schema for candidate documents |
| Interview | `recruitment` workflows, stages, interviews, panels, feedback, scorecards | `SELECT` applications, employees | none |
| Onboarding | `recruitment` offers, offer versions, onboarding tasks | `SELECT` applications, employees | Employee create, forwards caller token |
| Client / project | `delivery` clients, contacts, contracts, projects, roles, skill requirements, project documents | `SELECT` employees, skills | none |
| Resource management | `delivery` allocations, availability, backups, utilization, capacity | `SELECT` employees, projects, skills | none |
| AI orchestration | `ai.*` | none in the database | Gateway HTTP with the caller token |
| Knowledge | `knowledge.*` | none | none |
| Notification | `public.notifications` | Redis stream only | none |
| Audit | `SELECT` `public.audit_events` | none | none |

`public.audit_events` accepts inserts from domain services and is read by the audit service. Domain roles do not get `UPDATE` or `DELETE` on audit rows.

`public.approval_requests` and `public.approval_decisions` are written by the domain service that owns the entity. Organization service can read them for the inbox and can maintain workflow definitions.

`resume.*` is the shared resume-intelligence store. Recruitment writes `owner_type=candidate`. Employee service writes `owner_type=employee`. Workers claim rows with `FOR UPDATE SKIP LOCKED` and their owner type.

## Event names

Domain services enqueue `notification.requested` with `user_ids`, `title`, `body`, `category`, `entity_type`, and `entity_id`. The notification service is the consumer. Other event types stay on the stream for later consumers.

## Internal calls

There is no service superuser token. When one service calls another, it forwards the end-user `Authorization` header. The receiving service authorizes that user again.
