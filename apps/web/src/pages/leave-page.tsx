import { useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "../lib/api";
import { cell, person } from "../lib/demo";
import { Button, DataTable, Kpi, PageHeader, inputClass } from "../components/ui";
import { useRows } from "../hooks/use-rows";
import { Status } from "../components/status-badge";
import { QueryState } from "../components/query-state";

export function Leave() {
  const client = useQueryClient();
  const types = useQuery({ queryKey: ["leave-types"], queryFn: () => api<Array<{ id: string; name: string }>>("/api/v1/leave/types") });
  const requests = useRows("/api/v1/leave/requests");
  const balances = useRows("/api/v1/leave/balances");
  async function refresh() {
    await client.invalidateQueries({ queryKey: ["/api/v1/leave/requests"] });
    await client.invalidateQueries({ queryKey: ["/api/v1/leave/balances"] });
  }
  return (
    <section>
      <PageHeader title="Leave & Regularization" subtitle="Manager approval comes first. Longer requests and balance exceptions continue to HR." />
      <QueryState query={balances}>
        <div className="mb-4 grid grid-cols-2 gap-3 md:grid-cols-4">
          {(balances.data || []).map((row) => (
            <Kpi key={String(row.id)} label={cell(row.name)} value={`${cell(row.allocated)} allocated`} hint={`${cell(row.used)} used · ${cell(row.pending)} pending`} />
          ))}
        </div>
      </QueryState>
      <form className="mb-4 grid gap-3 rounded-2xl border border-line bg-white p-4 md:grid-cols-4 dark:border-[#344052] dark:bg-[#1B2432]" onSubmit={async (event) => {
        event.preventDefault();
        const data = new FormData(event.currentTarget);
        await api("/api/v1/leave/requests", { method: "POST", body: JSON.stringify({ leave_type_id: data.get("type"), start_date: data.get("start"), end_date: data.get("end"), reason: data.get("reason") }) });
        await refresh();
      }}>
        <select name="type" className={inputClass}>{(types.data || []).map((type) => <option key={type.id} value={type.id}>{type.name}</option>)}</select>
        <input name="start" type="date" className={inputClass} required />
        <input name="end" type="date" className={inputClass} required />
        <input name="reason" className={inputClass} placeholder="Reason" />
        <Button type="submit">Request leave</Button>
      </form>
      <QueryState query={requests}>
        <DataTable rows={requests.data || []} columns={[
          { key: "name", label: "Employee", render: person },
          { key: "leave_type", label: "Request", render: (row) => cell(row.leave_type) },
          { key: "start_date", label: "From", render: (row) => `${cell(row.start_date)} – ${cell(row.end_date)}` },
          { key: "days", label: "Days", render: (row) => cell(row.days) },
          { key: "status", label: "Status", render: (row) => <Status value={row.status} /> },
          { key: "id", label: "Actions", render: (row) => (
            <div className="flex flex-wrap gap-2">
              <Button kind="secondary" onClick={async () => { await api("/api/v1/leave/requests/" + row.id + "/decision", { method: "POST", body: JSON.stringify({ decision: "approve" }) }); await refresh(); }}>Approve</Button>
              <Button kind="danger" onClick={async () => { await api("/api/v1/leave/requests/" + row.id + "/decision", { method: "POST", body: JSON.stringify({ decision: "reject" }) }); await refresh(); }}>Reject</Button>
              <Button kind="secondary" onClick={async () => { await api("/api/v1/leave/requests/" + row.id + "/cancel", { method: "POST" }); await refresh(); }}>Cancel</Button>
            </div>
          ) },
        ]} />
      </QueryState>
    </section>
  );
}
