# Architecture

PeoplePulse is one Git repository of independently deployable FastAPI services and a React app. PostgreSQL remains the relational source of truth. Redis carries outbox/cache. **Qdrant** stores knowledge embeddings. The pgvector image is still used so historical `knowledge.embeddings` migrations remain valid; new indexing does not write knowledge vectors there. Services do not write another service’s tables except append-only `public.audit_events` and `public.approval_*`. Resume rows are split by `owner_type`.

Agents call the API gateway with the invoking user’s bearer token. They cannot run shell, SQL, or arbitrary HTTP.

Document intelligence lives in **knowledge-service**. Training, model registry, and MCP client configuration live in **ai-orchestration-service**. Those are not extra microservices.

See also `docs/architecture/overview.md` and `docs/architecture/service-ownership.md`.
