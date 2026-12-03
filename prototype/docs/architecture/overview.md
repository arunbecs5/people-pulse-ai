# PeoplePulse architecture

PeoplePulse is a monorepo of independently deployable services. The browser talks only to the API gateway. Domain services own their data and authorize every request themselves. The visual and navigation source is the Xooper prototype in `index.html`.

## Baseline inspection

This workspace started as a single static prototype (`index.html`, `README.md`). There was no `people-pulse-ui`, `people-pulse-api`, or `people-pulse-db` repository, and no Flyway `V1`–`V8` history to preserve. The migrations in `database/migrations` are the baseline schema for this repository. HRMS tables live in `public`. Recruitment tables live in `recruitment`. Later domains use `delivery`, `resume`, `knowledge`, and `ai` so ownership stays obvious if databases are split later.

## Runtime

```text
Browser (React)
    -> API Gateway (authn passthrough, correlation, rate limit, routing)
        -> domain services (FastAPI + asyncpg)
            -> PostgreSQL schemas owned by that service
            -> Redis (cache, rate limit, event stream)
            -> local upload volume
AI orchestration -> domain HTTP APIs only, using the caller’s token
Ollama -> optional local LLM and embeddings (never a default external provider)
```

## Request path

1. The gateway assigns or forwards `X-Request-ID`.
2. The gateway rate-limits by client IP using Redis when Redis is reachable.
3. The gateway proxies the path to the owning service and forwards `Authorization`.
4. The domain service verifies the JWT signature and expiry.
5. The route checks permission codes and record scope.
6. Writes run in a transaction with an audit row and, when other services must react, an outbox row.
7. A publisher in the owning service pushes unpublished outbox rows to the Redis stream `pp.events`.
8. The notification service consumes `notification.requested` events and stores in-app notifications.

## Outbox

Each owning schema has `outbox_events`. The publisher and the business write share a transaction boundary: the outbox insert commits with the change, and the publisher retries until Redis accepts the event. Consumers must be idempotent (`event_id` is the outbox id).

## Authorization

The gateway does not decide domain permissions. JWTs carry roles, permission codes, scope type, department, and employee id. Access tokens last 15 minutes by default. Refresh tokens are rotated, stored hashed, and delivered in an `HttpOnly` cookie. State-changing cookie calls must send `X-PeoplePulse-Request: 1`.

Record scope is one of `organization`, `department`, `reporting_chain`, `assigned`, or `self`. The broadest assigned role wins for the token. Module queries add their own rules (assigned jobs, assigned interviews, own resume).

Super Admin bypasses permission-code checks. Record filters for organization scope still apply to ordinary admin users through the permissions they hold. Agents never receive a token stronger than the caller’s token.

## AI boundary

- Default model traffic stays on the configured Ollama endpoint.
- `LLM_PROVIDER=mock` is explicit and labels output as a template.
- Generated job descriptions are drafts. Publishing requires an approved HR workflow step and `recruitment.job.publish`.
- Match scores explain evidence. They do not reject or advance candidates.
- There is no AI interviewer and no autonomous hiring, compensation, termination, leave-exception, skill-proficiency, or allocation decision.
- Agent writes return an action plan. The stored plan is executed only after the same user confirms, and the domain API authorizes the call again.

## Files

Uploads are stored under `UPLOAD_DIR` with a generated key. Downloads go through an authorized service route. A malware scanner adapter runs when `CLAMAV_HOST` is set. Otherwise the file is kept with `scan_status=skipped` and the API says scanning was not configured.

## Observability

Each service emits JSON logs, `/health`, `/ready` (database ping), and `/metrics`. Logs include `service` and `trace_id`.
