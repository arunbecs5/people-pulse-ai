# RBAC permission matrix

Permissions are codes (`module.action`), not role-name checks inside routes. Roles are bundles. Super Admin receives every code and can edit roles. The UI hides navigation the token cannot use. The API still enforces the same codes and record scope.

Scope values stored on `identity.user_roles`:

| Scope | Meaning |
|---|---|
| `self` | Own employee, attendance, leave, skills, documents |
| `reporting_chain` | Self plus direct and indirect reports |
| `department` | Same department as the signed-in employee |
| `assigned` | Assigned jobs, interviews, or projects |
| `organization` | All records the permission itself allows |

## Role bundles

| Permission | Employee | Manager | Interviewer | Hiring manager | Recruiter | HR | Project manager | Resource manager | Admin | Super Admin |
|---|---|---|---|---|---|---|---|---|---|---|
| Own profile read/update | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes |
| Employee directory in scope | self | chain |  |  |  | org | chain | org | org | org |
| Create or update employees |  |  |  |  |  | yes |  |  | yes | yes |
| Attendance self / check-in | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes |
| Team attendance and corrections |  | yes |  |  |  | yes |  |  | yes | yes |
| Biometric import and policies |  |  |  |  |  | yes |  |  | yes | yes |
| Leave request | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes |
| Leave approve (manager step) |  | yes |  |  |  | yes |  |  | yes | yes |
| Leave exception (HR step) |  |  |  |  |  | yes |  |  | yes | yes |
| Skill catalogue read | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes |
| Skill self confirmation | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes |
| Skill validation |  | chain |  |  |  | org |  |  | yes | yes |
| Catalogue administration |  |  |  |  |  | yes |  |  | yes | yes |
| Jobs in scope |  |  |  | assigned | assigned | org |  |  | org | org |
| JD draft and edit |  |  |  |  | yes | yes |  |  | yes | yes |
| Job approve / publish |  |  |  | approve |  | approve + publish |  |  | yes | yes |
| Candidates and resumes |  |  |  | read | yes | yes |  |  | yes | yes |
| Compensation on jobs and offers |  |  |  | read |  | yes |  |  | yes | yes |
| Interview schedule |  |  |  |  | yes | yes |  |  | yes | yes |
| Interview feedback |  |  | assigned | assigned |  | read |  |  | yes | yes |
| Interview decision |  |  |  | yes |  | yes |  |  | yes | yes |
| Offers and onboarding |  |  |  | approve | read | yes |  |  | yes | yes |
| Clients and projects |  | read |  |  |  | read | manage | read | yes | yes |
| Commercial values |  |  |  |  |  |  |  |  | yes | yes |
| Propose allocation |  |  |  |  |  |  | yes | yes | yes | yes |
| Confirm allocation |  |  |  |  |  |  |  | yes | yes | yes |
| Knowledge read | approved ACL | approved ACL | approved ACL | approved ACL | approved ACL | yes | yes | yes | yes | yes |
| Knowledge manage / approve |  |  |  |  |  | approve |  |  | yes | yes |
| Run AI agents | yes | yes |  | yes | yes | yes | yes | yes | yes | yes |
| Configure agents |  |  |  |  |  |  |  |  |  | yes |
| Users and roles |  |  |  |  |  |  |  |  | users | users + roles |
| Integrations and settings |  |  |  |  |  |  |  |  | settings | yes |
| Audit read |  |  |  |  |  | yes |  |  | yes | yes |

## Record rules that sit on top of the matrix

- Self-service profile updates cannot change manager, department, designation, status, or employee code.
- A person cannot approve their own leave, regularization, skill proficiency, offer, or allocation.
- Interview feedback can be submitted only by a panel member.
- Recruiters see requisitions they own or that HR scope grants them.
- Knowledge retrieval drops chunks the caller cannot read, including for agents.
- Resume download requires the candidate/employee scope that protects the parent record.

The seed migration is the source of the exact code list. Admin UI edits `role_permissions` after that seed. System role rows stay in place so the platform can always sign in a Super Admin.
