import { useQuery } from "@tanstack/react-query";
import { api } from "../lib/api";
import { cell } from "../lib/demo";
import { Kpi, PageHeader } from "../components/ui";
import { QueryState } from "../components/query-state";

export function Settings() {
  const query = useQuery({ queryKey: ["org-settings"], queryFn: () => api<Record<string, unknown>>("/api/v1/settings/organization") });
  const data = query.data;
  return (
    <section>
      <PageHeader title="Settings" subtitle="Organization profile, timezone, currency, and retention." />
      <QueryState query={query}>
        {data && (
          <div className="grid gap-3 md:grid-cols-2">
            <Kpi label="Organization" value={cell(data.name)} />
            <Kpi label="Timezone" value={cell(data.timezone)} />
            <Kpi label="Currency" value={cell(data.currency)} />
            <Kpi label="Retention days" value={cell(data.retention_days)} />
          </div>
        )}
      </QueryState>
    </section>
  );
}
