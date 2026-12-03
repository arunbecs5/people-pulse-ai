# Product requirements

PeoplePulse is an operational HRMS and talent-acquisition platform. Users complete the same authorized work through screens and through the AI workspace.

**In scope now:** identity/RBAC, employee self-service (profile, resume review, attendance, leave, regularization), recruitment (jobs, JD drafts, candidates, matching, interviews, offers, onboarding tasks), skills/gaps, clients/projects/allocations, knowledge RAG with Qdrant, training job records, AI agents that call domain APIs with the caller token.

**Out of scope until configured:** live calendar OAuth, ClamAV malware scanning, OCR binaries, GitLab/Redmine MCP, LLM fine-tuning, SSE token streaming.

**Non-negotiable:** no agent SQL; no silent mock success for missing adapters; Flyway V1–V8 unchanged; no SQLAlchemy; matching is not a hiring decision; Qdrant holds knowledge vectors, PostgreSQL holds documents and ACL.
