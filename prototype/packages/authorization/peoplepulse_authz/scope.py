from peoplepulse_auth.principal import Principal


class Args:
    def __init__(self) -> None:
        self.values: list = []

    def add(self, value):
        self.values.append(value)
        return f"${len(self.values)}"


def employee_filter(principal: Principal, args: Args, alias: str = "e") -> str:
    if "super_admin" in principal.roles:
        return "TRUE"
    if "employee.read" in principal.permissions and principal.scope_type == "organization":
        return "TRUE"
    if "employee.read" in principal.permissions and principal.scope_type == "department" and principal.department_id:
        return f"{alias}.department_id = {args.add(principal.department_id)}"
    if principal.employee_id and principal.has("employee.read_team", "attendance.read_team", "leave.read_team", "skills.read_team"):
        token = args.add(principal.employee_id)
        return (
            f"{alias}.id IN (WITH RECURSIVE chain AS ("
            f"SELECT id FROM public.employees WHERE id = {token} "
            f"UNION ALL SELECT emp.id FROM public.employees emp JOIN chain c ON emp.manager_id = c.id"
            f") SELECT id FROM chain)"
        )
    if principal.employee_id and "employee.read_self" in principal.permissions:
        return f"{alias}.id = {args.add(principal.employee_id)}"
    return "FALSE"
