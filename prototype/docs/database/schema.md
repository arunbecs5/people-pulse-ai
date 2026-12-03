# Database schema

PostgreSQL 16 with `pgcrypto` and `vector`. Flyway owns `database/migrations`. Reference data (roles, permissions, skills, leave types, workflows, agent registry, settings) is migration `V12`. Fictional people, candidates, and projects are only in `database/seed/demo.sql`, which Flyway does not run.

## Schemas

| Schema | Owner |
|---|---|
| `identity` | Identity service |
| `public` | HRMS services (organization, employee, attendance, leave, skills), plus notifications and audit |
| `recruitment` | Recruitment, interview, and onboarding services |
| `resume` | Shared resume intelligence, partitioned by `owner_type` |
| `delivery` | Client/project and resource services |
| `knowledge` | Knowledge service |
| `ai` | AI orchestration service |

## Identity

- `identity.users`, `identity.roles`, `identity.permissions`, `identity.role_permissions`, `identity.user_roles`
- `identity.refresh_tokens` stores a SHA-256 hash of the refresh token
- `identity.outbox_events`

`user_roles.scope_type` is `self`, `reporting_chain`, `department`, `assigned`, or `organization`.

## HRMS (`public`)

- Organization: `locations`, `departments`, `designations`, `teams`, `organization_settings`
- People: `employees`, `employee_documents`, `employee_work_history`, `employee_education`, `employee_certifications`, `employee_projects`
- Attendance: `shifts`, `shift_assignments`, `attendance_records`, `attendance_punches`, `attendance_regularizations`
- Leave: `leave_types`, `leave_policies`, `leave_balances`, `leave_requests`, `holidays`
- Skills: `skills`, `skill_aliases`, `employee_skills`, `employee_skill_history`, `learning_plans`
- Workflow: `approval_workflows`, `approval_workflow_steps`, `approval_requests`, `approval_decisions`
- Platform: `notifications`, `audit_events`, `outbox_events`, `integration_providers`

Employee skill rows keep self-assessed proficiency, manager-validated proficiency, AI-detected years, and employee-confirmed years in separate columns. AI extraction must not overwrite `manager_proficiency` or a `validated` row.

## Recruitment

- `job_requisitions`, `job_skills`, `job_descriptions`, `job_description_versions`
- `candidates`, `candidate_applications`, `candidate_skills`, `candidate_experience`, `candidate_education`, `candidate_certifications`, `candidate_documents`, `candidate_notes`, `candidate_timeline`, `candidate_job_match_scores`
- `interview_workflows`, `interview_stages`, `interviews`, `interview_panel`, `interview_feedback`, `interview_scorecards`
- `offers`, `offer_versions`, `onboarding_tasks`
- `recruitment.outbox_events`

`job_requisitions.match_weights` defaults to required skills 0.35, relevant experience 0.25, JD alignment 0.20, domain experience 0.10, certifications and education 0.10.

`publication_status` stays `unpublished` until an approved workflow and an authorized publish call.

## Resume intelligence

- `resume_documents`, `resume_parse_jobs`, `resume_extracted_profiles`, `resume_extracted_skills`, `resume_processing_events`

Jobs move `queued -> processing -> needs_review` or `failed`. Confirmation is a separate human step. Reprocessing inserts a new job and does not delete confirmed profile data.

## Delivery

- `clients`, `client_contacts`, `contracts`, `projects`, `project_roles`, `project_skill_requirements`, `project_documents`
- `resource_allocations`, `resource_availability`, `backup_resource_mappings`, `utilization_records`, `capacity_snapshots`

Allocations are inserted as `proposed`. They become `active` only through an authorized confirmation.

## Knowledge

- `documents`, `document_versions`, `processing_jobs`, `chunks`, `embeddings`, `access_policies`

Chunks keep a `tsvector` so retrieval still works when the embedding model is not installed. Embeddings use `vector(768)`, matching the default `nomic-embed-text` dimension. Changing dimension requires a new migration.

Documents are not retrievable until `status=approved`. Queries filter organization, department, role, and user policies.

## AI

- `agent_registry`, `agent_prompt_versions`, `agent_execution_runs`, `agent_tool_execution_logs`, `agent_approval_requests`

Model API keys and endpoints are environment settings, not columns. The registry stores the provider name, model name, and generation settings.

## Transaction rules

- Status changes, approval rows, audit rows, and outbox rows commit together.
- Biometric punches are idempotent on `(source, external_id)`.
- Resume bytes are idempotent on `sha256` plus owner.
- Cross-schema foreign keys reference master data (`employees`, `departments`, `skills`) without copying those rows.

## Recovery

Flyway community edition records history in `flyway_schema_history`. To undo a failed local migration, restore the database volume or write a forward fix migration. Do not edit an already applied versioned file. Take `pg_dump` before production upgrades. Retention of resumes and knowledge files follows `organization_settings.retention_days` and is a policy value, not a claim of legal compliance.
