# RBAC matrix

Ten system roles. Super admin short-circuits `Principal.has`. Other roles use permission codes from V12 plus V13 (`knowledge.summarize`, `training.read`, `training.manage`, `model.read`, `mcp.read`, `mcp.manage`).

Scope types: self, reporting_chain, department, assigned, organization. Domain SQL uses `peoplepulse_authz.scope.employee_filter`.

Agents inherit the caller. UI nav is filtered but never trusted.

Full code list: `docs/rbac/permission-matrix.md` and `database/migrations/V12__reference_seed.sql`.
