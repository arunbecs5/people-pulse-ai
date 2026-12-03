import { useState } from "react";
import { api } from "../lib/api";
import { cell } from "../lib/demo";
import { DataTable, PageHeader } from "../components/ui";
import { useRows } from "../hooks/use-rows";
import { Status } from "../components/status-badge";
import { QueryState } from "../components/query-state";

export function AgentRuns() {
  const query = useRows("/api/v1/agent-runs");
  const [detail, setDetail] = useState<Record<string, unknown> | null>(null);
  return (
    <section>
      <PageHeader title="Agent runs" subtitle="Execution history, tool logs, and status. Failed runs keep the error text." />
      <QueryState query={query}>
        <DataTable rows={query.data || []} columns={[
          { key: "agent_code", label: "Agent", render: (row) => <button className="font-semibold text-primary" onClick={async () => setDetail(await api("/api/v1/agent-runs/" + row.id))}>{cell(row.agent_code)}</button> },
          { key: "request_text", label: "Request", render: (row) => cell(row.request_text) },
          { key: "status", label: "Status", render: (row) => <Status value={row.status} /> },
          { key: "provider", label: "Provider", render: (row) => cell(row.provider) },
          { key: "duration_ms", label: "Duration", render: (row) => cell(row.duration_ms) },
          { key: "error", label: "Error", render: (row) => cell(row.error) },
        ]} />
      </QueryState>
      {detail && <pre className="mt-4 overflow-auto rounded-2xl border border-line bg-white p-4 text-sm dark:border-[#344052] dark:bg-[#1B2432]">{JSON.stringify(detail, null, 2)}</pre>}
    </section>
  );
}
