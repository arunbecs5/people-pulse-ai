# Agent architecture

Specialist agents are modules inside `services/ai-orchestration-service`. They are not separate deployables. The shared contract lives in `packages/agent-sdk`.

```text
User message
  -> rules-based intent selection (or LLM classification when INTENT_CLASSIFIER=llm)
  -> agent registry row (enabled, role, prompt version, tool allowlist, limits)
  -> permission check against the caller token
  -> tool calls to the API gateway with that same token
  -> read results returned directly
  -> write proposals stored as agent_approval_requests
  -> caller confirms the stored plan
  -> domain API executes and audits
  -> agent_execution_runs and tool logs
```

## Agents

| Code | Module | Purpose |
|---|---|---|
| `hr` | `agents/hr/hr_agent.py` | Employee lookup the caller may see, policy Q&A through knowledge search, workflow guidance |
| `manager` | `agents/manager/manager_agent.py` | Team attendance, skill gaps, pending approvals, capacity |
| `recruitment` | `agents/recruitment/recruitment_agent.py` | Pipeline questions and hand-off to JD, resume, and matching helpers |
| `jd_generation` | `agents/recruitment/jd_generation_agent.py` | Drafts a structured JD through the recruitment API |
| `candidate_resume` | `agents/recruitment/candidate_resume_agent.py` | Explains parse status and extracted evidence |
| `candidate_matching` | `agents/recruitment/candidate_matching_agent.py` | Explains stored match scores |
| `interview` | `agents/interview/interview_agent.py` | Question suggestions, scorecard drafts, feedback summary, missing feedback |
| `resource` | `agents/resource/resource_agent.py` | Availability, skill match, bench, backup suggestions, utilization |
| `attendance` | `agents/attendance/attendance_agent.py` | Missing punches, team or self summary, policy text |
| `leave` | `agents/leave/leave_agent.py` | Balances, policy text, request drafting |
| `skill_extraction` | `agents/skills/skill_extraction_agent.py` | Runs inside resume processing, not as a free-form SQL tool |
| `skill_normalization` | `agents/skills/skill_normalization_agent.py` | Maps names onto the catalogue |
| `skill_mapping` | `agents/skills/skill_mapping_agent.py` | Gap and learning suggestions from confirmed skills |
| `employee_resume` | `agents/employee/employee_resume_agent.py` | Employee parse status and suggestion review |
| `knowledge` | `agents/knowledge/knowledge_agent.py` | ACL-filtered retrieval with citations |
| `admin` | `agents/admin/admin_agent.py` | Configuration and access-review guidance for administrators |

Skill extraction and normalization are also called directly by the resume worker so parsing does not depend on a chat session.

## Registry

Administrators with `ai.agent.manage` can change enablement, model name, temperature, system prompt, tool allowlist, allowed roles, approval policy, step limit, timeout, and rate limit. Saving a prompt inserts `agent_prompt_versions` and increments the version. Rollback points the registry at an older version and writes a new version row so history stays append-only.

Secrets stay in the environment (`OLLAMA_BASE_URL`). The database stores the provider id and model name only.

## Human confirmation

`approval_policy=writes` is the default. A tool that would create or change a business record returns an action plan. The plan’s method, path, and body are stored server-side. Confirm sends the approval id. The client cannot substitute a different body. The domain service authorizes the forwarded token.

Agents do not call hiring, compensation, termination, leave-exception, publish, proficiency-validation, or allocation-confirm tools. Those remain ordinary API actions for the authorized human role.

## Limits

Each run stores status, duration, model metadata, token counts when the provider returns them, errors, and the approval id. The registry `max_steps`, `timeout_seconds`, and `rate_limit_per_hour` are enforced in the runtime. Tool names outside the allowlist are rejected and logged.
