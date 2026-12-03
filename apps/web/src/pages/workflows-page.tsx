import { cell } from "../lib/demo";
import { DataTable, PageHeader } from "../components/ui";
import { useRows } from "../hooks/use-rows";
import { QueryState } from "../components/query-state";

export function Workflows() {
  const query = useRows("/api/v1/interview-workflows");
  return (
    <section>
      <PageHeader title="Interview Workflows" subtitle="Each job can point at its own human interview workflow." />
      <QueryState query={query}>
        <div className="mb-4 grid gap-3 md:grid-cols-3">
          {(query.data || []).map((row) => (
            <div key={String(row.id)} className="rounded-2xl border border-line bg-white p-4 dark:border-[#344052] dark:bg-[#1B2432]">
              <b className="text-xs">{cell(row.name)}</b>
              <p className="mt-1 text-[10px] text-muted">{cell(row.job_family)}</p>
              <p className="mt-3 text-xs">{cell(row.description)}</p>
            </div>
          ))}
        </div>
        <DataTable rows={query.data || []} columns={[
          { key: "name", label: "Workflow", render: (row) => cell(row.name) },
          { key: "job_family", label: "Job family", render: (row) => cell(row.job_family) },
          { key: "is_template", label: "Template", render: (row) => cell(row.is_template) },
        ]} />
      </QueryState>
    </section>
  );
}
