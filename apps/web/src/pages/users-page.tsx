import { cell } from "../lib/demo";
import { DataTable } from "../components/ui";
import { useRows } from "../hooks/use-rows";
import { Status } from "../components/status-badge";
import { QueryState } from "../components/query-state";
import { ModulePage } from "../components/module-page";

export function Users() {
  const roles = useRows("/api/v1/roles");
  return (
    <section className="space-y-6">
      <ModulePage
        title="Users & RBAC"
        subtitle="Users, roles, and permission bundles."
        path="/api/v1/users"
        overview="Invite, deactivate, and assign roles. API authorization is independent of the navigation you see."
        columns={[
          { key: "full_name", label: "User", render: (row) => cell(row.full_name) },
          { key: "email", label: "Email", render: (row) => cell(row.email) },
          { key: "roles", label: "Role", render: (row) => cell(row.roles) },
          { key: "status", label: "Status", render: (row) => <Status value={row.status} /> },
        ]}
      />
      <h2 className="text-sm font-bold">Roles</h2>
      <QueryState query={roles}>
        <DataTable rows={roles.data || []} columns={[
          { key: "name", label: "Role", render: (row) => cell(row.name) },
          { key: "code", label: "Code", render: (row) => cell(row.code) },
          { key: "description", label: "Description", render: (row) => cell(row.description) },
        ]} />
      </QueryState>
    </section>
  );
}
