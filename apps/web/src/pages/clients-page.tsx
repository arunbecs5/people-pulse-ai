import { cell } from "../lib/demo";
import { DataTable, PageHeader } from "../components/ui";
import { useRows } from "../hooks/use-rows";
import { Status } from "../components/status-badge";
import { QueryState } from "../components/query-state";

export function Clients() {
  const clients = useRows("/api/v1/clients");
  const projects = useRows("/api/v1/projects");
  return (
    <section className="space-y-6">
      <PageHeader title="Clients & Projects" subtitle="Accounts, contracts, and delivery work." />
      <QueryState query={clients}>
        <DataTable rows={clients.data || []} columns={[
          { key: "name", label: "Client", render: (row) => cell(row.name) },
          { key: "industry", label: "Industry", render: (row) => cell(row.industry) },
          { key: "status", label: "Status", render: (row) => <Status value={row.status} /> },
        ]} />
      </QueryState>
      <h2 className="text-sm font-bold">Projects</h2>
      <QueryState query={projects}>
        <DataTable rows={projects.data || []} columns={[
          { key: "name", label: "Project", render: (row) => cell(row.name) },
          { key: "client_name", label: "Client", render: (row) => cell(row.client_name) },
          { key: "start_date", label: "Start", render: (row) => cell(row.start_date) },
          { key: "end_date", label: "End", render: (row) => cell(row.end_date) },
          { key: "status", label: "Status", render: (row) => <Status value={row.status} /> },
        ]} />
      </QueryState>
    </section>
  );
}
