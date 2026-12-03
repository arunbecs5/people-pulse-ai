# Approval workflows

Definitions live in `public.approval_workflows` and steps in `public.approval_workflow_steps`. Domain services open a request through `peoplepulse_common.workflow.open_approval`; they do not hardcode who the next approver is.

Seeded codes: `leave_request`, `attendance_regularization`, `skill_validation`, `job_publication`, `offer_approval`, `resource_allocation`.

Rules:

- The requester cannot approve their own request.
- Manager steps resolve through `employees.manager_id`.
- Exception steps (HR) apply when policy flags `exception`.
- AI may prepare a write plan; confirmation still hits the domain API, which opens the workflow.
