import { Link } from "react-router-dom";
import { Button, DataTable, Kpi, PageHeader } from "../components/ui";
import { Status } from "../components/status-badge";
import { QueryState } from "../components/query-state";
import { useRows } from "../hooks/use-rows";
import { cell, person } from "../lib/demo";

export function Team() {
  const team = useRows("/api/v1/manager/team");
  const pendingLeave = (team.data || []).reduce((sum, row) => sum + Number(row.pending_leave || 0), 0);
  const pendingReg = (team.data || []).reduce((sum, row) => sum + Number(row.pending_regularization || 0), 0);
  return (
    <section className="space-y-5">
      <PageHeader
        title="My Team"
        subtitle="Direct reports in your reporting chain. Approvals still use the leave and attendance workflows."
        actions={<Link to="/policies"><Button kind="secondary">Open approvals</Button></Link>}
      />
      <div className="grid grid-cols-2 gap-3 md:grid-cols-3">
        <Kpi label="Team members" value={(team.data || []).length} />
        <Kpi label="Leave waiting" value={pendingLeave} hint="Pending manager or HR" />
        <Kpi label="Regularization waiting" value={pendingReg} />
      </div>
      <QueryState query={team}>
        <DataTable rows={team.data || []} columns={[
          { key: "name", label: "Employee", render: (row) => <Link className="font-semibold text-primary" to={"/employees/" + row.id}>{person(row)}</Link> },
          { key: "employee_code", label: "ID", render: (row) => cell(row.employee_code) },
          { key: "designation", label: "Role", render: (row) => cell(row.designation) },
          { key: "status", label: "Status", render: (row) => <Status value={row.status} /> },
          { key: "pending_leave", label: "Leave", render: (row) => cell(row.pending_leave) },
          { key: "pending_regularization", label: "Regularization", render: (row) => cell(row.pending_regularization) },
        ]} emptyTitle="No direct reports" emptyBody="Managers see employees who report to them. HR with organization scope can open the employee directory." />
      </QueryState>
    </section>
  );
}
