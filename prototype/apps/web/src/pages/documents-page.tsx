import { useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { api } from "../lib/api";
import { cell } from "../lib/demo";
import { Button, Card, DataTable, PageHeader, inputClass } from "../components/ui";
import { useRows } from "../hooks/use-rows";
import { Status } from "../components/status-badge";
import { QueryState } from "../components/query-state";

export function Documents() {
  const client = useQueryClient();
  const docs = useRows("/api/v1/knowledge/documents");
  const [selected, setSelected] = useState<Record<string, unknown> | null>(null);
  const [question, setQuestion] = useState("What dates and actions are in this document?");
  async function openDocument(id: string) {
    setSelected(await api("/api/v1/knowledge/documents/" + id));
  }
  return (
    <section className="space-y-4">
      <PageHeader title="Document Intelligence" subtitle="Ingestion, summarization, and follow-up questions with citations. Summaries are stored artifacts, not training jobs." />
      <form className="flex flex-wrap gap-3" onSubmit={async (event) => {
        event.preventDefault();
        await api("/api/v1/knowledge/documents/upload", { method: "POST", body: new FormData(event.currentTarget) });
        await client.invalidateQueries({ queryKey: ["/api/v1/knowledge/documents"] });
      }}>
        <input name="file" type="file" className={inputClass} />
        <input name="title" className={inputClass} placeholder="Title" />
        <input name="category" className={inputClass} placeholder="Category" />
        <Button type="submit">Upload</Button>
      </form>
      <QueryState query={docs}>
        <DataTable rows={docs.data || []} columns={[
          { key: "title", label: "Document", render: (row) => <button className="font-semibold text-primary" onClick={() => openDocument(String(row.id))}>{cell(row.title)}</button> },
          { key: "category", label: "Category", render: (row) => cell(row.category) },
          { key: "status", label: "Approval", render: (row) => <Status value={row.status} /> },
          { key: "processing_status", label: "Pipeline", render: (row) => <Status value={row.processing_status} /> },
          { key: "id", label: "Actions", render: (row) => (
            <div className="flex flex-wrap gap-2">
              <Button kind="secondary" onClick={() => api("/api/v1/knowledge/documents/" + row.id + "/approve", { method: "POST" })}>Approve</Button>
              <Button kind="secondary" onClick={() => api("/api/v1/knowledge/documents/" + row.id + "/reindex", { method: "POST" })}>Index</Button>
              <Button kind="secondary" onClick={async () => setSelected(await api("/api/v1/knowledge/documents/" + row.id + "/summarize", { method: "POST" }))}>Summarize</Button>
            </div>
          ) },
        ]} />
      </QueryState>
      {selected && (
        <Card>
          <b>{cell(selected.title || selected.document_id)}</b>
          <p className="mt-2 text-sm">{cell((selected.summary as Record<string, unknown> | undefined)?.detailed || selected.short)}</p>
          <form className="mt-4 flex gap-2" onSubmit={async (event) => {
            event.preventDefault();
            const result = await api<Record<string, unknown>>("/api/v1/knowledge/query", { method: "POST", body: JSON.stringify({ question, document_id: selected.id || selected.document_id, limit: 5 }) });
            setSelected({ ...selected, followup: result });
          }}>
            <input className={inputClass} value={question} onChange={(event) => setQuestion(event.target.value)} />
            <Button type="submit">Ask follow-up</Button>
          </form>
          {selected.followup ? <pre className="mt-3 whitespace-pre-wrap text-sm">{cell((selected.followup as Record<string, unknown>).answer)}</pre> : null}
        </Card>
      )}
    </section>
  );
}
