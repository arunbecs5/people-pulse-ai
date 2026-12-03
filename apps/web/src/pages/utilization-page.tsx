import { useQuery } from "@tanstack/react-query";
import { api } from "../lib/api";
import { cell } from "../lib/demo";
import { DataTable, Kpi, PageHeader } from "../components/ui";
import { useRows } from "../hooks/use-rows";
import { QueryState } from "../components/query-state";

export function Utilization() {
  const forecast = useRows("/api/v1/utilization/forecast");
  const summary = useQuery({ queryKey: ["util-summary"], queryFn: () => api<Record<string, unknown>>("/api/v1/utilization/summary") });
  return (
    <section>
      <PageHeader title="Utilization & Forecast" subtitle="Calculated from allocation dates. This is not a separate forecasting model." />
      {summary.data && (
        <div className="mb-4 grid grid-cols-2 gap-3 md:grid-cols-4">
          <Kpi label="People" value={cell(summary.data.people)} />
          <Kpi label="Bench" value={cell(summary.data.bench)} />
          <Kpi label="Avg allocated" value={`${cell(summary.data.average_allocated)}%`} />
          <Kpi label="Avg billable" value={`${cell(summary.data.average_billable)}%`} />
        </div>
      )}
      <QueryState query={forecast}>
        <DataTable rows={forecast.data || []} columns={[
          { key: "horizon", label: "Horizon (days)", render: (row) => cell(row.horizon) },
          { key: "people", label: "People", render: (row) => cell(row.people) },
          { key: "committed_pct", label: "Committed %", render: (row) => cell(row.committed_pct) },
        ]} />
      </QueryState>
    </section>
  );
}
