# Entity relationships

```mermaid
erDiagram
  USERS ||--o{ USER_ROLES : has
  ROLES ||--o{ USER_ROLES : grants
  ROLES ||--o{ ROLE_PERMISSIONS : includes
  PERMISSIONS ||--o{ ROLE_PERMISSIONS : named
  USERS ||--o| EMPLOYEES : signs_in_as
  DEPARTMENTS ||--o{ EMPLOYEES : contains
  EMPLOYEES ||--o{ EMPLOYEES : manages
  EMPLOYEES ||--o{ EMPLOYEE_SKILLS : has
  SKILLS ||--o{ EMPLOYEE_SKILLS : catalogues
  SKILLS ||--o{ SKILL_ALIASES : aliases
  EMPLOYEES ||--o{ ATTENDANCE_RECORDS : punches
  EMPLOYEES ||--o{ LEAVE_REQUESTS : requests
  LEAVE_TYPES ||--o{ LEAVE_REQUESTS : types
  APPROVAL_WORKFLOWS ||--o{ APPROVAL_REQUESTS : routes
  APPROVAL_REQUESTS ||--o{ APPROVAL_DECISIONS : records

  JOB_REQUISITIONS ||--o{ JOB_SKILLS : requires
  SKILLS ||--o{ JOB_SKILLS : maps
  JOB_REQUISITIONS ||--|| JOB_DESCRIPTIONS : describes
  JOB_DESCRIPTIONS ||--o{ JOB_DESCRIPTION_VERSIONS : versions
  CANDIDATES ||--o{ CANDIDATE_APPLICATIONS : applies
  JOB_REQUISITIONS ||--o{ CANDIDATE_APPLICATIONS : receives
  CANDIDATE_APPLICATIONS ||--o{ INTERVIEWS : schedules
  INTERVIEW_WORKFLOWS ||--o{ INTERVIEW_STAGES : orders
  INTERVIEWS ||--o{ INTERVIEW_FEEDBACK : collects
  CANDIDATE_APPLICATIONS ||--o| OFFERS : results_in
  OFFERS ||--o{ ONBOARDING_TASKS : tracks

  RESUME_DOCUMENTS ||--o{ RESUME_PARSE_JOBS : parsed_by
  RESUME_PARSE_JOBS ||--o| RESUME_EXTRACTED_PROFILES : extracts
  RESUME_EXTRACTED_PROFILES ||--o{ RESUME_EXTRACTED_SKILLS : suggests

  CLIENTS ||--o{ PROJECTS : commissions
  PROJECTS ||--o{ RESOURCE_ALLOCATIONS : staffs
  EMPLOYEES ||--o{ RESOURCE_ALLOCATIONS : allocated

  KNOWLEDGE_DOCUMENTS ||--o{ KNOWLEDGE_CHUNKS : chunks
  KNOWLEDGE_CHUNKS ||--o| KNOWLEDGE_EMBEDDINGS : embeds

  AGENT_REGISTRY ||--o{ AGENT_EXECUTION_RUNS : executes
  AGENT_EXECUTION_RUNS ||--o{ AGENT_TOOL_EXECUTION_LOGS : calls
  AGENT_EXECUTION_RUNS ||--o| AGENT_APPROVAL_REQUESTS : confirms
```

Master employee, department, and user rows are not duplicated into recruitment or delivery. Those schemas store foreign keys.
