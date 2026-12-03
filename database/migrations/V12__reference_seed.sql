INSERT INTO identity.permissions (code, module, action, description) VALUES
('identity.user.read', 'identity', 'read', 'List and view users'),
('identity.user.invite', 'identity', 'invite', 'Invite users'),
('identity.user.update', 'identity', 'update', 'Update users'),
('identity.user.disable', 'identity', 'disable', 'Disable users'),
('identity.role.manage', 'identity', 'manage', 'Create roles and edit permissions'),
('identity.permission.read', 'identity', 'read', 'List permission codes'),
('org.department.read', 'organization', 'read', 'View departments, teams, and locations'),
('org.department.manage', 'organization', 'manage', 'Manage organization structure'),
('org.settings.manage', 'organization', 'manage', 'Manage organization settings'),
('employee.read', 'employee', 'read', 'Read employees in organization scope'),
('employee.read_self', 'employee', 'read_self', 'Read own employee profile'),
('employee.read_team', 'employee', 'read_team', 'Read reporting-chain employees'),
('employee.create', 'employee', 'create', 'Create employees'),
('employee.update', 'employee', 'update', 'Update employment records'),
('employee.update_self', 'employee', 'update_self', 'Update permitted own profile fields'),
('employee.document.read', 'employee', 'document_read', 'Read employee documents in scope'),
('employee.document.upload', 'employee', 'document_upload', 'Upload own documents and resume'),
('attendance.read', 'attendance', 'read', 'Read own attendance'),
('attendance.read_team', 'attendance', 'read_team', 'Read team attendance'),
('attendance.checkin', 'attendance', 'checkin', 'Check in and check out'),
('attendance.manage', 'attendance', 'manage', 'Manage shifts and attendance records'),
('attendance.approve', 'attendance', 'approve', 'Approve attendance corrections'),
('attendance.import', 'attendance', 'import', 'Import biometric punches'),
('attendance.policy.manage', 'attendance', 'policy', 'Manage attendance policy'),
('leave.read', 'leave', 'read', 'Read own leave'),
('leave.read_team', 'leave', 'read_team', 'Read team leave'),
('leave.request', 'leave', 'request', 'Request and cancel own leave'),
('leave.approve', 'leave', 'approve', 'Approve manager leave step'),
('leave.approve_exception', 'leave', 'exception', 'Approve HR leave exceptions'),
('leave.policy.manage', 'leave', 'policy', 'Manage leave types and policies'),
('leave.balance.manage', 'leave', 'balance', 'Adjust leave balances'),
('skills.catalogue.read', 'skills', 'read', 'Read the skills catalogue'),
('skills.catalogue.manage', 'skills', 'manage', 'Manage the skills catalogue'),
('skills.read', 'skills', 'read', 'Read skill profiles in scope'),
('skills.read_team', 'skills', 'read_team', 'Read team skill profiles'),
('skills.update_self', 'skills', 'update_self', 'Confirm or edit own skill suggestions'),
('skills.validate', 'skills', 'validate', 'Validate proficiency for reports'),
('skills.learning.manage', 'skills', 'learning', 'Manage learning plans'),
('recruitment.job.read', 'recruitment', 'read', 'Read job requisitions in scope'),
('recruitment.job.create', 'recruitment', 'create', 'Create job requisitions'),
('recruitment.job.update', 'recruitment', 'update', 'Edit requisitions and JD drafts'),
('recruitment.job.approve', 'recruitment', 'approve', 'Approve a job description'),
('recruitment.job.publish', 'recruitment', 'publish', 'Publish an approved job'),
('recruitment.compensation.read', 'recruitment', 'compensation', 'Read requisition compensation'),
('recruitment.candidate.read', 'recruitment', 'read', 'Read candidates in scope'),
('recruitment.candidate.create', 'recruitment', 'create', 'Create candidates'),
('recruitment.candidate.update', 'recruitment', 'update', 'Update candidates and confirm parses'),
('recruitment.resume.upload', 'recruitment', 'upload', 'Upload candidate resumes'),
('interview.read', 'interview', 'read', 'Read interviews in scope'),
('interview.schedule', 'interview', 'schedule', 'Schedule interviews'),
('interview.feedback', 'interview', 'feedback', 'Submit assigned interview feedback'),
('interview.decide', 'interview', 'decide', 'Record a human interview decision'),
('offer.read', 'offer', 'read', 'Read offers without compensation unless separately granted'),
('offer.create', 'offer', 'create', 'Create offers'),
('offer.approve', 'offer', 'approve', 'Approve offers'),
('offer.compensation.read', 'offer', 'compensation', 'Read offer compensation'),
('onboarding.manage', 'onboarding', 'manage', 'Manage onboarding tasks'),
('delivery.client.read', 'delivery', 'read', 'Read clients'),
('delivery.client.manage', 'delivery', 'manage', 'Manage clients and contracts'),
('delivery.project.read', 'delivery', 'read', 'Read projects'),
('delivery.project.manage', 'delivery', 'manage', 'Manage projects'),
('delivery.commercial.read', 'delivery', 'commercial', 'Read budgets and contract values'),
('resource.read', 'resource', 'read', 'Read allocations and utilization'),
('resource.allocate', 'resource', 'allocate', 'Propose allocations'),
('resource.approve', 'resource', 'approve', 'Confirm allocations'),
('resource.forecast', 'resource', 'forecast', 'Read capacity forecasts'),
('knowledge.read', 'knowledge', 'read', 'Search approved knowledge the caller can access'),
('knowledge.manage', 'knowledge', 'manage', 'Upload and reindex knowledge'),
('knowledge.approve', 'knowledge', 'approve', 'Approve knowledge documents'),
('ai.agent.read', 'ai', 'read', 'View agent configuration'),
('ai.agent.execute', 'ai', 'execute', 'Run allowed agents'),
('ai.agent.manage', 'ai', 'manage', 'Configure agents and prompts'),
('ai.run.read', 'ai', 'runs', 'Read agent execution history'),
('notification.read', 'notification', 'read', 'Read own notifications'),
('audit.read', 'audit', 'read', 'Read the audit trail'),
('integration.manage', 'integration', 'manage', 'Manage integration configuration');

INSERT INTO identity.roles (code, name, description) VALUES
('super_admin', 'Super Admin', 'Platform configuration, roles, agents, and integrations'),
('admin', 'Admin', 'Operational administration across the organization'),
('hr', 'HR', 'Employee and recruitment operations'),
('recruiter', 'Recruiter', 'Requisitions, candidates, and scheduling in assigned scope'),
('hiring_manager', 'Hiring Manager', 'Hiring approval and interview decisions for assigned jobs'),
('manager', 'Manager', 'Reporting-chain people management'),
('employee', 'Employee', 'Self-service'),
('resource_manager', 'Resource Manager', 'Allocation and utilization'),
('project_manager', 'Project Manager', 'Client project delivery'),
('interviewer', 'Interviewer', 'Assigned interview feedback');

INSERT INTO identity.role_permissions (role_id, permission_id)
SELECT r.id, p.id FROM identity.roles r CROSS JOIN identity.permissions p WHERE r.code = 'super_admin';

INSERT INTO identity.role_permissions (role_id, permission_id)
SELECT r.id, p.id
FROM identity.roles r
JOIN identity.permissions p ON p.code <> 'identity.role.manage' AND p.code <> 'ai.agent.manage'
WHERE r.code = 'admin';

INSERT INTO identity.role_permissions (role_id, permission_id)
SELECT r.id, p.id FROM identity.roles r JOIN identity.permissions p ON p.code = ANY (ARRAY[
  'org.department.read','org.department.manage','employee.read','employee.read_self','employee.read_team','employee.create','employee.update','employee.update_self','employee.document.read','employee.document.upload',
  'attendance.read','attendance.read_team','attendance.checkin','attendance.manage','attendance.approve','attendance.import','attendance.policy.manage',
  'leave.read','leave.read_team','leave.request','leave.approve','leave.approve_exception','leave.policy.manage','leave.balance.manage',
  'skills.catalogue.read','skills.catalogue.manage','skills.read','skills.read_team','skills.update_self','skills.validate','skills.learning.manage',
  'recruitment.job.read','recruitment.job.create','recruitment.job.update','recruitment.job.approve','recruitment.job.publish','recruitment.compensation.read',
  'recruitment.candidate.read','recruitment.candidate.create','recruitment.candidate.update','recruitment.resume.upload',
  'interview.read','interview.schedule','interview.feedback','interview.decide',
  'offer.read','offer.create','offer.approve','offer.compensation.read','onboarding.manage',
  'delivery.client.read','delivery.project.read','knowledge.read','knowledge.manage','knowledge.approve',
  'ai.agent.read','ai.agent.execute','notification.read','audit.read','identity.user.read','identity.permission.read'
])
WHERE r.code = 'hr';

INSERT INTO identity.role_permissions (role_id, permission_id)
SELECT r.id, p.id FROM identity.roles r JOIN identity.permissions p ON p.code = ANY (ARRAY[
  'employee.read_self','employee.update_self','employee.document.upload','attendance.read','attendance.checkin','leave.read','leave.request',
  'skills.catalogue.read','skills.update_self','org.department.read','knowledge.read','notification.read','ai.agent.execute',
  'recruitment.job.read','recruitment.job.create','recruitment.job.update','recruitment.candidate.read','recruitment.candidate.create','recruitment.candidate.update','recruitment.resume.upload',
  'interview.read','interview.schedule','offer.read'
])
WHERE r.code = 'recruiter';

INSERT INTO identity.role_permissions (role_id, permission_id)
SELECT r.id, p.id FROM identity.roles r JOIN identity.permissions p ON p.code = ANY (ARRAY[
  'employee.read_self','employee.update_self','employee.document.upload','attendance.read','attendance.checkin','leave.read','leave.request',
  'skills.catalogue.read','skills.update_self','org.department.read','knowledge.read','notification.read','ai.agent.execute',
  'recruitment.job.read','recruitment.job.approve','recruitment.compensation.read','recruitment.candidate.read',
  'interview.read','interview.feedback','interview.decide','offer.read','offer.approve','offer.compensation.read'
])
WHERE r.code = 'hiring_manager';

INSERT INTO identity.role_permissions (role_id, permission_id)
SELECT r.id, p.id FROM identity.roles r JOIN identity.permissions p ON p.code = ANY (ARRAY[
  'employee.read_self','employee.read_team','employee.update_self','employee.document.read','employee.document.upload',
  'attendance.read','attendance.read_team','attendance.checkin','attendance.approve',
  'leave.read','leave.read_team','leave.request','leave.approve',
  'skills.catalogue.read','skills.read_team','skills.update_self','skills.validate',
  'org.department.read','delivery.project.read','resource.read','knowledge.read','notification.read','ai.agent.execute'
])
WHERE r.code = 'manager';

INSERT INTO identity.role_permissions (role_id, permission_id)
SELECT r.id, p.id FROM identity.roles r JOIN identity.permissions p ON p.code = ANY (ARRAY[
  'employee.read_self','employee.update_self','employee.document.upload',
  'attendance.read','attendance.checkin','leave.read','leave.request',
  'skills.catalogue.read','skills.update_self','org.department.read','knowledge.read','notification.read','ai.agent.execute'
])
WHERE r.code = 'employee';

INSERT INTO identity.role_permissions (role_id, permission_id)
SELECT r.id, p.id FROM identity.roles r JOIN identity.permissions p ON p.code = ANY (ARRAY[
  'employee.read_self','employee.update_self','employee.document.upload','employee.read','attendance.read','attendance.checkin','leave.read','leave.request',
  'skills.catalogue.read','skills.read','skills.update_self','org.department.read','delivery.client.read','delivery.project.read',
  'resource.read','resource.allocate','resource.approve','resource.forecast','knowledge.read','notification.read','ai.agent.execute'
])
WHERE r.code = 'resource_manager';

INSERT INTO identity.role_permissions (role_id, permission_id)
SELECT r.id, p.id FROM identity.roles r JOIN identity.permissions p ON p.code = ANY (ARRAY[
  'employee.read_self','employee.read_team','employee.update_self','employee.document.upload','attendance.read','attendance.checkin','leave.read','leave.request',
  'skills.catalogue.read','skills.read_team','skills.update_self','org.department.read',
  'delivery.client.read','delivery.client.manage','delivery.project.read','delivery.project.manage',
  'resource.read','resource.allocate','knowledge.read','notification.read','ai.agent.execute'
])
WHERE r.code = 'project_manager';

INSERT INTO identity.role_permissions (role_id, permission_id)
SELECT r.id, p.id FROM identity.roles r JOIN identity.permissions p ON p.code = ANY (ARRAY[
  'employee.read_self','employee.update_self','attendance.read','attendance.checkin','leave.read','leave.request',
  'skills.catalogue.read','skills.update_self','knowledge.read','notification.read','interview.read','interview.feedback'
])
WHERE r.code = 'interviewer';

INSERT INTO public.shifts (name, start_time, end_time, grace_minutes, is_default)
VALUES ('General', '09:00', '18:00', 15, true);

INSERT INTO public.leave_types (code, name, paid, annual_allowance) VALUES
('annual', 'Annual leave', true, 18),
('sick', 'Sick leave', true, 8),
('unpaid', 'Unpaid leave', false, 0);

INSERT INTO public.leave_policies (leave_type_id, name, rules)
SELECT id, name || ' policy', '{"exception_if_days_gt": 5, "exception_if_balance_exceeded": true}'::jsonb
FROM public.leave_types;

INSERT INTO public.approval_workflows (code, name, module, description) VALUES
('leave_request', 'Leave request', 'leave', 'Manager approval, then HR when an exception rule matches'),
('attendance_regularization', 'Attendance regularization', 'attendance', 'Manager approval, then HR for exceptions'),
('skill_validation', 'Skill validation', 'skills', 'Reporting manager validates proficiency'),
('job_publication', 'Job publication', 'recruitment', 'HR approval before a requisition can be published'),
('offer_approval', 'Offer approval', 'offer', 'Hiring manager then HR'),
('resource_allocation', 'Resource allocation', 'resource', 'Resource manager confirmation before activation');

INSERT INTO public.approval_workflow_steps (workflow_id, step_order, approver_type, approver_role_code, sla_hours, is_exception_step)
SELECT id, 1, 'manager', NULL, 48, false FROM public.approval_workflows WHERE code IN ('leave_request', 'attendance_regularization', 'skill_validation');
INSERT INTO public.approval_workflow_steps (workflow_id, step_order, approver_type, approver_role_code, sla_hours, is_exception_step)
SELECT id, 2, 'role', 'hr', 48, true FROM public.approval_workflows WHERE code IN ('leave_request', 'attendance_regularization');
INSERT INTO public.approval_workflow_steps (workflow_id, step_order, approver_type, approver_role_code, sla_hours, is_exception_step)
SELECT id, 1, 'role', 'hr', 48, false FROM public.approval_workflows WHERE code = 'job_publication';
INSERT INTO public.approval_workflow_steps (workflow_id, step_order, approver_type, approver_role_code, sla_hours, is_exception_step)
SELECT id, 1, 'role', 'hiring_manager', 48, false FROM public.approval_workflows WHERE code = 'offer_approval';
INSERT INTO public.approval_workflow_steps (workflow_id, step_order, approver_type, approver_role_code, sla_hours, is_exception_step)
SELECT id, 2, 'role', 'hr', 48, false FROM public.approval_workflows WHERE code = 'offer_approval';
INSERT INTO public.approval_workflow_steps (workflow_id, step_order, approver_type, approver_role_code, sla_hours, is_exception_step)
SELECT id, 1, 'role', 'resource_manager', 48, false FROM public.approval_workflows WHERE code = 'resource_allocation';

INSERT INTO public.skills (name, skill_type, category, description) VALUES
('Python', 'technical', 'Language', 'Python application development'),
('FastAPI', 'technical', 'Framework', 'FastAPI service development'),
('PostgreSQL', 'technical', 'Data', 'Relational PostgreSQL'),
('React', 'technical', 'Framework', 'React user interfaces'),
('TypeScript', 'technical', 'Language', 'TypeScript'),
('JavaScript', 'technical', 'Language', 'JavaScript'),
('Docker', 'technical', 'Platform', 'Container packaging'),
('Kubernetes', 'technical', 'Platform', 'Container orchestration'),
('AWS', 'technical', 'Cloud', 'Amazon Web Services'),
('Java', 'technical', 'Language', 'Java application development'),
('Selenium', 'technical', 'Testing', 'Selenium test automation'),
('Playwright', 'technical', 'Testing', 'Playwright test automation'),
('SQL', 'technical', 'Data', 'Structured query language'),
('Communication', 'soft', 'Collaboration', 'Clear written and verbal communication'),
('Leadership', 'soft', 'Collaboration', 'Team leadership');

INSERT INTO public.skill_aliases (skill_id, alias)
SELECT id, 'Postgres' FROM public.skills WHERE name = 'PostgreSQL'
UNION ALL SELECT id, 'K8s' FROM public.skills WHERE name = 'Kubernetes'
UNION ALL SELECT id, 'JS' FROM public.skills WHERE name = 'JavaScript'
UNION ALL SELECT id, 'TS' FROM public.skills WHERE name = 'TypeScript'
UNION ALL SELECT id, 'Amazon Web Services' FROM public.skills WHERE name = 'AWS';

INSERT INTO public.integration_providers (code, name, category, secret_ref, status) VALUES
('biometric', 'Biometric attendance', 'attendance', 'BIOMETRIC_WEBHOOK_SECRET', 'not_configured'),
('calendar', 'Calendar', 'scheduling', 'CALENDAR_CLIENT_SECRET', 'not_configured'),
('email', 'Email delivery', 'notification', 'SMTP_PASSWORD', 'not_configured'),
('payroll', 'Payroll', 'hr', 'PAYROLL_API_TOKEN', 'not_configured');

INSERT INTO ai.agent_registry (code, name, description, agent_type, system_prompt, tool_allowlist, allowed_roles) VALUES
('hr', 'HR Agent', 'Employee information, policy questions, and HR workflow guidance.', 'hr',
 'You are the PeoplePulse HR assistant. Use only tool results. Do not invent employee facts. Do not change employment status.',
 ARRAY['employees.lookup','knowledge.search','leave.policy'], ARRAY['hr','admin','super_admin']),
('manager', 'Manager Agent', 'Team insights, availability, skill gaps, and approval guidance.', 'manager',
 'You are the PeoplePulse manager assistant. Limit answers to the caller reporting scope. Do not validate proficiency yourself.',
 ARRAY['employees.lookup','attendance.summary','skills.gaps','skills.profile'], ARRAY['manager','hr','admin','super_admin']),
('recruitment', 'Recruitment Agent', 'Pipeline questions and routing to JD, resume, and matching help.', 'recruitment',
 'You are the PeoplePulse recruitment assistant. Never reject a candidate or publish a job.',
 ARRAY['recruitment.jobs','recruitment.pipeline','recruitment.match'], ARRAY['recruiter','hr','hiring_manager','admin','super_admin']),
('jd_generation', 'JD Generation Agent', 'Drafts a job description for human editing and HR approval.', 'recruitment',
 'Draft a structured job description from the supplied brief. It is a draft until HR approves it.',
 ARRAY['recruitment.draft_jd'], ARRAY['recruiter','hr','admin','super_admin']),
('candidate_resume', 'Candidate Resume Agent', 'Explains resume parse status and extracted evidence.', 'recruitment',
 'Explain extracted resume evidence. Do not treat unconfirmed extraction as verified.',
 ARRAY['recruitment.pipeline'], ARRAY['recruiter','hr','admin','super_admin']),
('candidate_matching', 'Candidate Matching Agent', 'Explains stored match scores and evidence.', 'recruitment',
 'Explain the stored match score. State that the score is not a hiring decision.',
 ARRAY['recruitment.match'], ARRAY['recruiter','hr','hiring_manager','admin','super_admin']),
('interview', 'Interview Agent', 'Question suggestions, scorecard drafts, and feedback summaries.', 'interview',
 'Help human interviewers prepare. Do not conduct the interview or decide the outcome.',
 ARRAY['interviews.list','interviews.suggest_questions','interviews.summarize_feedback'], ARRAY['recruiter','hr','interviewer','hiring_manager','admin','super_admin']),
('resource', 'Resource Agent', 'Availability, skill match, bench, backup, and utilization.', 'resource',
 'Recommend resources from tool data. Allocation stays proposed until a person confirms it.',
 ARRAY['resources.search','resources.utilization','resources.propose_allocation','skills.profile'], ARRAY['resource_manager','project_manager','manager','admin','super_admin']),
('attendance', 'Attendance Agent', 'Missing punches, summaries, and attendance policy guidance.', 'attendance',
 'Summarize attendance from tool data. Do not approve exceptions.',
 ARRAY['attendance.summary','attendance.anomalies'], ARRAY['employee','manager','hr','admin','super_admin']),
('leave', 'Leave Agent', 'Balances, policy questions, and leave request drafts.', 'leave',
 'Answer from leave balances and policy. Requests require the caller to confirm the plan.',
 ARRAY['leave.balances','leave.policy','leave.propose_request'], ARRAY['employee','manager','hr','admin','super_admin']),
('skill_mapping', 'Skills Agent', 'Skill gaps and learning suggestions from confirmed skills.', 'skills',
 'Use confirmed and validated skills. Keep AI-detected years separate from manager proficiency.',
 ARRAY['skills.profile','skills.gaps','knowledge.search'], ARRAY['employee','manager','hr','admin','super_admin']),
('employee_resume', 'Employee Resume Agent', 'Employee resume parsing and skill suggestion review.', 'employee',
 'Help the employee review suggestions. Do not overwrite validated skills.',
 ARRAY['skills.profile'], ARRAY['employee','manager','hr','admin','super_admin']),
('knowledge', 'Knowledge Agent', 'Internal document questions with citations.', 'knowledge',
 'Answer only from retrieved chunks the caller can access. Cite the document title.',
 ARRAY['knowledge.search'], ARRAY['employee','manager','hr','recruiter','admin','super_admin']),
('admin', 'Admin Agent', 'Configuration, access review, and administrative guidance.', 'admin',
 'Explain configuration and recent audit events. Do not change roles or permissions.',
 ARRAY['agents.describe','audit.recent','knowledge.search'], ARRAY['admin','super_admin']);

INSERT INTO ai.agent_prompt_versions (agent_id, version_no, system_prompt, notes)
SELECT id, 1, system_prompt, 'Initial prompt' FROM ai.agent_registry;

INSERT INTO recruitment.interview_workflows (name, job_family, description) VALUES
('Engineering standard', 'Engineering', 'Screening, technical, and hiring manager rounds'),
('General hiring', 'General', 'Screening and hiring manager round');

INSERT INTO recruitment.interview_stages (workflow_id, stage_order, name, interviewer_role, mandatory, duration_minutes, scorecard_criteria)
SELECT id, 1, 'Recruiter screen', 'recruiter', true, 30, '[{"name":"Communication","scale":5},{"name":"Role fit","scale":5}]'::jsonb
FROM recruitment.interview_workflows WHERE name = 'Engineering standard';
INSERT INTO recruitment.interview_stages (workflow_id, stage_order, name, interviewer_role, mandatory, duration_minutes, scorecard_criteria)
SELECT id, 2, 'Technical', 'interviewer', true, 60, '[{"name":"Technical depth","scale":5},{"name":"Problem solving","scale":5}]'::jsonb
FROM recruitment.interview_workflows WHERE name = 'Engineering standard';
INSERT INTO recruitment.interview_stages (workflow_id, stage_order, name, interviewer_role, mandatory, duration_minutes, scorecard_criteria)
SELECT id, 3, 'Hiring manager', 'hiring_manager', true, 45, '[{"name":"Team fit","scale":5},{"name":"Ownership","scale":5}]'::jsonb
FROM recruitment.interview_workflows WHERE name = 'Engineering standard';
INSERT INTO recruitment.interview_stages (workflow_id, stage_order, name, interviewer_role, mandatory, duration_minutes, scorecard_criteria)
SELECT id, 1, 'Recruiter screen', 'recruiter', true, 30, '[{"name":"Communication","scale":5}]'::jsonb
FROM recruitment.interview_workflows WHERE name = 'General hiring';
INSERT INTO recruitment.interview_stages (workflow_id, stage_order, name, interviewer_role, mandatory, duration_minutes, scorecard_criteria)
SELECT id, 2, 'Hiring manager', 'hiring_manager', true, 45, '[{"name":"Role fit","scale":5}]'::jsonb
FROM recruitment.interview_workflows WHERE name = 'General hiring';
