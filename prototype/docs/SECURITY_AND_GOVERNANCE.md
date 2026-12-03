# Security and governance

- JWT access + refresh cookies. API authorization is independent of navigation.
- Record scope uses reporting hierarchy (`employee_filter`).
- Compensation, personal documents, and offer pay are permission-gated.
- Files are stored locally with signed download keys; ClamAV is optional.
- Agents inherit the caller token and tool allowlist. Writes that change leave or attendance require an action plan plus confirm.
- Audit events are append-only in `public.audit_events`.
- Knowledge retrieval re-checks PostgreSQL ACL after Qdrant search. Qdrant filters are not sufficient authorization.
