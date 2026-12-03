import { useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "../lib/api";
import { cell } from "../lib/demo";
import { Button, DataTable, PageHeader } from "../components/ui";
import { useRows } from "../hooks/use-rows";
import { Status } from "../components/status-badge";
import { QueryState } from "../components/query-state";

export function Models() {
  const client = useQueryClient();
  const query = useRows("/api/v1/models");
  const provider = useQuery({ queryKey: ["ai-provider"], queryFn: () => api<Record<string, unknown>>("/api/v1/ai/provider") });
  const mcp = useRows("/api/v1/mcp/servers");
  return (
    <section className="space-y-6">
      <PageHeader title="Model management" subtitle="Ollama models are registered here. The app does not download large models at startup." />
      {provider.data && <p className="text-sm text-muted">{cell(provider.data.provider)} · reachable {cell(provider.data.reachable)} · {cell(provider.data.note)}</p>}
      <QueryState query={query}>
        <DataTable rows={query.data || []} columns={[
          { key: "name", label: "Model", render: (row) => cell(row.name) },
          { key: "provider", label: "Provider", render: (row) => cell(row.provider) },
          { key: "model_type", label: "Type", render: (row) => cell(row.model_type) },
          { key: "deployment_status", label: "Status", render: (row) => <Status value={row.deployment_status} /> },
          { key: "embedding_dimension", label: "Dimension", render: (row) => cell(row.embedding_dimension) },
          { key: "id", label: "Health", render: (row) => <Button kind="secondary" onClick={async () => { await api("/api/v1/models/" + row.id + "/test", { method: "POST" }); await client.invalidateQueries({ queryKey: ["/api/v1/models"] }); }}>Test</Button> },
        ]} />
      </QueryState>
      <h2 className="text-base font-bold">MCP servers</h2>
      <QueryState query={mcp}>
        <DataTable rows={mcp.data || []} columns={[
          { key: "name", label: "Server", render: (row) => cell(row.name) },
          { key: "status", label: "Status", render: (row) => <Status value={row.status} /> },
          { key: "enabled", label: "Enabled", render: (row) => cell(row.enabled) },
          { key: "secret_ref", label: "Secret ref", render: (row) => cell(row.secret_ref) },
          { key: "id", label: "Discover", render: (row) => <Button kind="secondary" onClick={() => api("/api/v1/mcp/servers/" + row.id + "/discover", { method: "POST" })}>Discover tools</Button> },
        ]} />
      </QueryState>
    </section>
  );
}
