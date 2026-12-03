-- JD Generation Agent drafts a preview only. Chat never creates or publishes a requisition.

UPDATE ai.agent_registry
SET tool_allowlist = ARRAY['recruitment.draft_jd'],
    system_prompt = 'Draft a structured job description from the supplied conversation. Return a preview only. Do not create or publish a requisition. Ask only for facts that are still missing.',
    updated_at = now()
WHERE code = 'jd_generation';
