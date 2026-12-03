import { cell, person } from "../lib/demo";
import { DataTable, Kpi, PageHeader } from "../components/ui";
import { useRows } from "../hooks/use-rows";
import { Status } from "../components/status-badge";
import { QueryState } from "../components/query-state";

export function Organization() {
  const query = useRows("/api/v1/organization/chart");
  const departments = useRows("/api/v1/departments");
  return (
    <section className="space-y-6">
      <PageHeader title="Teams & Organization" subtitle="Departments, reporting managers, and headcount from live employee records." />
      <QueryState query={departments}>
        <div className="grid gap-3 md:grid-cols-4">
          {(departments.data || []).map((row) => <Kpi key={String(row.id)} label={cell(row.name)} value={cell(row.code)} />)}
        </div>
      </QueryState>
      <QueryState query={query}>
        <DataTable rows={query.data || []} columns={[
          { key: "name", label: "Person", render: person },
          { key: "employee_code", label: "ID", render: (row) => cell(row.employee_code) },
          { key: "department", label: "Department", render: (row) => cell(row.department) },
          { key: "designation", label: "Designation", render: (row) => cell(row.designation) },
          { key: "status", label: "Status", render: (row) => <Status value={row.status} /> },
        ]} />
      </QueryState>
    </section>
  );
}
