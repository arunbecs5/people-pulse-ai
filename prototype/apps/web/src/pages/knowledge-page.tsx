import { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { api, ApiError } from "../lib/api";
import { asRows, cell } from "../lib/demo";
import { Button, Card, DataTable, ErrorNote, PageHeader, inputClass } from "../components/ui";
import { Status } from "../components/status-badge";
import { useRows } from "../hooks/use-rows";
import { QueryState } from "../components/query-state";

export function Knowledge() {
  const client = useQueryClient();
  const documents = useRows("/api/v1/knowledge/documents");
  const [question, setQuestion] = useState("What is the leave policy?");
  const [answer, setAnswer] = useState<Record<string, unknown> | null>(null);
  const [error, setError] = useState("");
  const infra = useQuery({ queryKey: ["knowledge-status"], queryFn: () => api<Record<string, unknown>>("/api/v1/knowledge/status") });
  async function act(path: string, method = "POST") {
    setError("");
    try {
      await api(path, { method });
      await client.invalidateQueries({ queryKey: ["/api/v1/knowledge/documents"] });
      await client.invalidateQueries({ queryKey: ["knowledge-status"] });
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "The request failed");
    }
  }
  return (
    <section className="space-y-6">
      <PageHeader title="Knowledge Base" subtitle="Approved documents only, filtered by access policy. Indexing is RAG into Qdrant, not model training." />
      {infra.data ? <p className="text-sm text-muted">{cell(infra.data.note)} Collection {cell(infra.data.collection)} · reachable {cell(infra.data.reachable)}</p> : null}
      {error ? <ErrorNote message={error} /> : null}
      <QueryState query={documents}>
        <DataTable rows={documents.data || []} columns={[
          { key: "title", label: "Source", render: (row) => cell(row.title) },
          { key: "category", label: "Category", render: (row) => cell(row.category) },
          { key: "access_scope", label: "Access", render: (row) => cell(row.access_scope) },
          { key: "processing_status", label: "Processing", render: (row) => <Status value={row.processing_status || row.status} /> },
          { key: "status", label: "Approval", render: (row) => <Status value={row.status} /> },
          { key: "id", label: "Actions", render: (row) => (
            <div className="flex flex-wrap gap-2">
              <Button kind="secondary" onClick={() => act("/api/v1/knowledge/documents/" + row.id + "/approve")}>Approve</Button>
              <Button kind="secondary" onClick={() => act("/api/v1/knowledge/documents/" + row.id + "/reindex")}>Reindex</Button>
              <Button kind="danger" onClick={() => act("/api/v1/knowledge/documents/" + row.id, "DELETE")}>Delete</Button>
            </div>
          ) },
        ]} />
      </QueryState>
      <Card>
        <b>Ask with citations</b>
        <form className="mt-3 flex gap-2" onSubmit={async (event) => { event.preventDefault(); setAnswer(await api("/api/v1/knowledge/query", { method: "POST", body: JSON.stringify({ question, limit: 5 }) })); }}>
          <input className={inputClass} value={question} onChange={(event) => setQuestion(event.target.value)} />
          <Button type="submit">Ask</Button>
        </form>
        {answer && (
          <div className="mt-4 text-[15px]">
            <p>{cell(answer.answer)}</p>
            <div className="mt-3 space-y-2">
              {asRows(answer.citations).map((citation, index) => (
                <div key={index} className="rounded-xl bg-canvas p-3 text-sm dark:bg-[#242337]">
                  <b>{cell(citation.title)}</b>
                  <p className="text-muted">{cell(citation.excerpt)}</p>
                </div>
              ))}
            </div>
          </div>
        )}
      </Card>
    </section>
  );
}
