import { useQueryClient } from "@tanstack/react-query";
import { api } from "../lib/api";
import { cell, person } from "../lib/demo";
import { Button, DataTable, PageHeader } from "../components/ui";
import { useRows } from "../hooks/use-rows";
import { Status } from "../components/status-badge";
import { QueryState } from "../components/query-state";

export function Policies() {
  const client = useQueryClient();
  const workflows = useRows("/api/v1/approval-workflows");
  const inbox = useRows("/api/v1/approvals");
  async function decide(id: unknown, decision: string) {
    await api("/api/v1/approvals/" + id + "/decision", { method: "POST", body: JSON.stringify({ decision }) });
    await client.invalidateQueries({ queryKey: ["/api/v1/approvals"] });
  }
  return (
    <section className="space-y-6">
      <PageHeader title="Policies & Approvals" subtitle="Workflow definitions and the approval inbox for your role. Self-approval is rejected by the API." />
      <QueryState query={workflows}>
        <DataTable rows={workflows.data || []} columns={[
          { key: "name", label: "Policy", render: (row) => cell(row.name) },
          { key: "module", label: "Module", render: (row) => cell(row.module) },
          { key: "description", label: "Path", render: (row) => cell(row.description) },
          { key: "active", label: "Active", render: (row) => cell(row.active) },
        ]} />
      </QueryState>
      <h2 className="text-sm font-bold">Inbox</h2>
      <QueryState query={inbox}>
        <DataTable rows={inbox.data || []} columns={[
          { key: "name", label: "Requester", render: person },
          { key: "module", label: "Module", render: (row) => cell(row.module) },
          { key: "entity_type", label: "Entity", render: (row) => cell(row.entity_type) },
          { key: "current_step", label: "Step", render: (row) => cell(row.current_step) },
          { key: "status", label: "Status", render: (row) => <Status value={row.status} /> },
          { key: "id", label: "Decision", render: (row) => (
            <div className="flex gap-2">
              <Button kind="secondary" onClick={() => decide(row.id, "approve")}>Approve</Button>
              <Button kind="danger" onClick={() => decide(row.id, "reject")}>Reject</Button>
            </div>
          ) },
        ]} />
      </QueryState>
    </section>
  );
}
