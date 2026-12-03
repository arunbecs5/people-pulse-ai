# Agent tool permissions

Tools live in `services/ai-orchestration-service/tools`. A tool runs only when all of the following are true:

1. The agent registry allowlist contains the tool name.
2. The caller’s roles intersect the agent’s allowed roles.
3. The caller’s JWT contains the tool’s permission code (Super Admin excepted).
4. The HTTP call uses the caller’s bearer token, so the domain service checks scope again.
5. Write tools stop at an approval plan unless the run is a confirmation of that stored plan.

Shell, arbitrary SQL, and arbitrary HTTP tools are not registered.

| Tool | Permission | Effect |
|---|---|---|
| `employees.lookup` | `employee.read` or `employee.read_team` or `employee.read_self` | Read people in scope |
| `attendance.summary` | `attendance.read` or `attendance.read_team` | Read attendance |
| `attendance.anomalies` | `attendance.read` or `attendance.read_team` | List missing punches |
| `leave.balances` | `leave.read` or `leave.read_team` | Read balances |
| `leave.policy` | `leave.read` | Read leave types and policy text |
| `leave.propose_request` | `leave.request` | Plan a leave request. Does not submit it |
| `skills.profile` | `skills.read` or `skills.read_team` or `skills.update_self` | Read skill rows |
| `skills.gaps` | `skills.read_team` or `skills.read` | Compare team skills with catalogue demand |
| `recruitment.jobs` | `recruitment.job.read` | List jobs in scope |
| `recruitment.pipeline` | `recruitment.candidate.read` | Count applications by stage |
| `recruitment.draft_jd` | `recruitment.job.update` | Plan a JD draft through the recruitment API |
| `recruitment.match` | `recruitment.candidate.read` | Read a stored score and evidence |
| `interviews.list` | `interview.read` or `interview.feedback` | List interviews in scope |
| `interviews.suggest_questions` | `interview.schedule` or `interview.feedback` | Return question suggestions |
| `interviews.summarize_feedback` | `interview.read` or `interview.decide` | Summarize submitted feedback |
| `resources.search` | `resource.read` | Skill and availability search |
| `resources.utilization` | `resource.read` or `resource.forecast` | Read utilization |
| `resources.propose_allocation` | `resource.allocate` | Plan a proposed allocation |
| `knowledge.search` | `knowledge.read` | ACL-filtered chunks and citations |
| `audit.recent` | `audit.read` | Recent audit rows |
| `agents.describe` | `ai.agent.read` or `ai.agent.manage` | Registry metadata |

## Not available to agents

- `recruitment.job.publish`
- Offer compensation edits and offer approval
- Employee status changes
- Leave exception decisions
- `skills.validate` as a write
- `resource.approve`
- Interview decision submission
- Role or permission edits

An administrator can remove tools from an allowlist. They cannot add a tool that is not in this table.
