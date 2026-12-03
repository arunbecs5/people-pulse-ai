import { useQueryClient } from "@tanstack/react-query";
import { api } from "../lib/api";
import { cell } from "../lib/demo";
import { Button, DataTable, PageHeader } from "../components/ui";
import { useRows } from "../hooks/use-rows";
import { Status } from "../components/status-badge";
import { QueryState } from "../components/query-state";

export function Training() {
  const client = useQueryClient();
  const datasets = useRows("/api/v1/training/datasets");
  const jobs = useRows("/api/v1/training/jobs");
  return (
    <section className="space-y-6">
      <PageHeader
        title="Training Pipelines"
        subtitle="RAG indexing, evaluation, and dataset preparation. Fine-tune jobs stay unsupported unless a trainer is configured. Indexing is not model training."
        actions={<Button onClick={async () => { await api("/api/v1/training/jobs", { method: "POST", body: JSON.stringify({ pipeline_type: "knowledge_index" }) }); await client.invalidateQueries({ queryKey: ["/api/v1/training/jobs"] }); }}>Queue knowledge index</Button>}
      />
      <div className="flex flex-wrap gap-2">
        {["dataset_prep", "summarization_eval", "embedding_eval", "prompt_eval", "fine_tune", "model_register"].map((type) => (
          <Button key={type} kind="secondary" onClick={async () => {
            const datasetId = datasets.data && datasets.data[0] ? datasets.data[0].id : undefined;
            await api("/api/v1/training/jobs", { method: "POST", body: JSON.stringify({ pipeline_type: type, dataset_id: datasetId }) });
            await client.invalidateQueries({ queryKey: ["/api/v1/training/jobs"] });
          }}>{type.replaceAll("_", " ")}</Button>
        ))}
      </div>
      <QueryState query={jobs}>
        <DataTable rows={jobs.data || []} columns={[
          { key: "pipeline_type", label: "Pipeline", render: (row) => cell(row.pipeline_type) },
          { key: "dataset_name", label: "Dataset", render: (row) => cell(row.dataset_name) },
          { key: "stage", label: "Stage", render: (row) => cell(row.stage) },
          { key: "status", label: "Status", render: (row) => <Status value={row.status} /> },
          { key: "error", label: "Error", render: (row) => cell(row.error) },
          { key: "id", label: "Control", render: (row) => (
            <div className="flex gap-2">
              <Button kind="secondary" onClick={() => api("/api/v1/training/jobs/" + row.id + "/cancel", { method: "POST" })}>Cancel</Button>
              <Button kind="secondary" onClick={() => api("/api/v1/training/jobs/" + row.id + "/retry", { method: "POST" })}>Retry</Button>
            </div>
          ) },
        ]} />
      </QueryState>
      <h2 className="text-base font-bold">Datasets</h2>
      <QueryState query={datasets}>
        <DataTable rows={datasets.data || []} columns={[
          { key: "name", label: "Dataset", render: (row) => cell(row.name) },
          { key: "dataset_type", label: "Type", render: (row) => cell(row.dataset_type) },
          { key: "contains_personal_data", label: "Personal data", render: (row) => cell(row.contains_personal_data) },
          { key: "status", label: "Status", render: (row) => <Status value={row.status} /> },
        ]} />
      </QueryState>
    </section>
  );
}
