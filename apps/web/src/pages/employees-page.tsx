import { Link } from "react-router-dom";
import { cell, person } from "../lib/demo";
import { Status } from "../components/status-badge";
import { ModulePage } from "../components/module-page";

export function Employees() {
  return (
    <ModulePage
      title="Employee Directory"
      subtitle="People records from the employee service, filtered by your reporting scope."
      path="/api/v1/employees"
      overview="Search employees, review department and manager, and open the profile that your role can see."
      columns={[
        { key: "name", label: "Employee", render: (row) => <Link className="font-semibold text-primary" to={"/employees/" + row.id}>{person(row)}</Link> },
        { key: "employee_code", label: "ID", render: (row) => cell(row.employee_code) },
        { key: "department", label: "Department", render: (row) => cell(row.department) },
        { key: "designation", label: "Designation", render: (row) => cell(row.designation) },
        { key: "manager_name", label: "Manager", render: (row) => cell(row.manager_name) },
        { key: "status", label: "Status", render: (row) => <Status value={row.status} /> },
      ]}
    />
  );
}
