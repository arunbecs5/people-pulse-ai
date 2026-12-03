import { ReactNode } from "react";
import { useRows } from "../hooks/use-rows";
import { OverviewCard } from "./overview-card";
import { QueryState } from "./query-state";
import { DataTable, PageHeader, type Column } from "./ui";

export function ModulePage({ title, subtitle, path, columns, overview, actions }: { title: string; subtitle: string; path: string; columns: Column[]; overview: string; actions?: ReactNode }) {
  const query = useRows(path);
  return (
    <section>
      <PageHeader title={title} subtitle={subtitle} actions={actions} />
      <div className="mb-4 grid gap-3 lg:grid-cols-3">
        <div className="lg:col-span-2"><OverviewCard title="Module overview" body={overview} /></div>
        <div className="rounded-2xl border border-line bg-white p-4 dark:border-[#344052] dark:bg-[#1B2432]">
          <b className="text-sm">Records</b>
          <p className="mt-2 text-xs text-muted">{query.data ? `${query.data.length} loaded from the API` : "Waiting for the API"}</p>
        </div>
      </div>
      <QueryState query={query}><DataTable rows={query.data || []} columns={columns} /></QueryState>
    </section>
  );
}

export function ModuleBody({ path, overview, columns }: { path: string; overview: string; columns: Column[] }) {
  const query = useRows(path);
  return (
    <>
      <div className="mb-4"><OverviewCard title="Module overview" body={overview} /></div>
      <QueryState query={query}><DataTable rows={query.data || []} columns={columns} /></QueryState>
    </>
  );
}
