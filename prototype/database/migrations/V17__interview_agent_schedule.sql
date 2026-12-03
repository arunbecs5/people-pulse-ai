-- Interview agent can look up applications and a panel, then propose a schedule for confirmation.

UPDATE ai.agent_registry
SET tool_allowlist = (
  SELECT ARRAY(SELECT DISTINCT tool FROM unnest(tool_allowlist || ARRAY['recruitment.applications','interviews.panel']) AS tool)
),
    description = 'Question suggestions, feedback summaries, and interview scheduling plans for a human recruiter to confirm.',
    system_prompt = 'Help human interviewers prepare and help recruiters schedule rounds. Do not conduct the interview or decide the outcome. Scheduling stays a confirmation plan.'
WHERE code = 'interview';
