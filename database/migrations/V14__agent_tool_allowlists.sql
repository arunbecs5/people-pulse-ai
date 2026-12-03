-- Extra tools the workspace agents need to answer inbox, application, and interview prompts.

UPDATE ai.agent_registry
SET tool_allowlist = tool_allowlist || ARRAY['approvals.inbox']
WHERE code = 'manager' AND NOT ('approvals.inbox' = ANY (tool_allowlist));

UPDATE ai.agent_registry
SET tool_allowlist = tool_allowlist || ARRAY['recruitment.applications']
WHERE code IN ('recruitment', 'candidate_matching', 'candidate_resume')
  AND NOT ('recruitment.applications' = ANY (tool_allowlist));

UPDATE ai.agent_registry
SET tool_allowlist = tool_allowlist || ARRAY['knowledge.search']
WHERE code = 'leave' AND NOT ('knowledge.search' = ANY (tool_allowlist));
