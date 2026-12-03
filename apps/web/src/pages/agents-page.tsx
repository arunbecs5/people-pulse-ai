import { cell } from "../lib/demo";
import { DataTable, ErrorNote, PageHeader } from "../components/ui";
import { useRows } from "../hooks/use-rows";
import { Status } from "../components/status-badge";
import { QueryState } from "../components/query-state";

export function Agents() {
  const query = useRows("/api/v1/agents");
  const runs = useRows("/api/v1/agent-runs");
  return (
    <section className="space-y-4">
      <PageHeader title="AI Agents" subtitle="Configuration is stored in PostgreSQL. The model endpoint stays in the environment, not in the database." />
      <QueryState query={query}>
        <div className="mb-4 grid gap-3 md:grid-cols-3">
          {(query.data || []).slice(0, 6).map((row) => (
            <div key={String(row.id || row.code)} className="rounded-2xl border border-line bg-white p-4 dark:border-[#344052] dark:bg-[#1B2432]">
              <b className="text-xs">{cell(row.name)}</b>
              <p className="mt-2 text-[10px] text-muted">{cell(row.description)}</p>
              <div className="mt-3"><Status value={row.enabled ? "active" : "disabled"} /></div>
            </div>
          ))}
        </div>
        <DataTable rows={query.data || []} columns={[
          { key: "name", label: "Agent", render: (row) => cell(row.name) },
          { key: "agent_type", label: "Type", render: (row) => cell(row.agent_type) },
          { key: "provider", label: "Provider", render: (row) => cell(row.provider) },
          { key: "model_name", label: "Model", render: (row) => cell(row.model_name) },
          { key: "enabled", label: "Enabled", render: (row) => cell(row.enabled) },
        ]} />
      </QueryState>
      <h2 className="text-sm font-bold">Execution history</h2>
      {runs.isError && <ErrorNote message="Execution history requires agent run permission." />}
      {runs.data && <DataTable rows={runs.data} columns={[
        { key: "agent_code", label: "Agent", render: (row) => cell(row.agent_code) },
        { key: "request_text", label: "Request", render: (row) => cell(row.request_text) },
        { key: "status", label: "Status", render: (row) => <Status value={row.status} /> },
        { key: "provider", label: "Provider", render: (row) => cell(row.provider) },
        { key: "duration_ms", label: "Duration", render: (row) => cell(row.duration_ms) },
      ]} />}
    </section>
  );
}
