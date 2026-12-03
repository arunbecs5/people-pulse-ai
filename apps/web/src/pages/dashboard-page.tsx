import { Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { api } from "../lib/api";
import { cell } from "../lib/demo";
import { useSession } from "../stores/session";
import { Badge, Button, Card, Kpi } from "../components/ui";
import { useRows } from "../hooks/use-rows";
import { Status } from "../components/status-badge";
import { QueryState } from "../components/query-state";

export function Dashboard() {
  const user = useSession((state) => state.user);
  const query = useQuery({ queryKey: ["overview"], queryFn: () => api<{ cards: Record<string, Record<string, unknown>> }>("/api/v1/dashboard/overview") });
  const approvals = useRows("/api/v1/approvals");
  const cards = query.data?.cards || {};
  const number = (card: string, key: string) => {
    const value = cards[card]?.[key];
    if (cards[card]?.unavailable) return "—";
    return value == null ? "—" : String(value);
  };
  return (
    <section className="space-y-5">
      <p className="text-xs text-muted">{new Date().toLocaleDateString(undefined, { weekday: "long", day: "numeric", month: "long", year: "numeric" })}</p>
      <h1 className="text-[1.65rem] font-extrabold tracking-tight">Good to see you, {user?.name.split(" ")[0]}</h1>
      <p className="text-sm text-muted">Live counts from the services your role can reach.</p>
      <div className="grid grid-cols-2 gap-3 xl:grid-cols-5">
        <Kpi label="Active employees" value={number("employees", "active")} hint={cards.employees?.unavailable ? "Employee service offline" : "From employee records"} />
        <Kpi label="Present today" value={number("attendance", "present")} hint={`${number("attendance", "late")} late`} />
        <Kpi label="Leave waiting" value={number("leave", "pending_manager")} hint={`${number("leave", "pending_hr")} with HR`} />
        <Kpi label="Open requisitions" value={number("jobs", "total")} hint={`${number("jobs", "published")} published`} />
        <Kpi label="Bench" value={number("utilization", "bench")} hint={`${cell(cards.utilization?.average_allocated)}% allocated`} />
      </div>
      <div className="soft-banner rounded-2xl px-6 py-5">
        <span className="text-xs font-bold uppercase tracking-widest text-[#4038B8]">PeoplePulse copilot</span>
        <h2 className="mt-2 text-xl font-bold text-ink">Ask across people, hiring, and delivery</h2>
        <p className="mt-1 text-sm text-[#4038B8]">Agents use your permissions. Interview schedules wait for confirmation. Hiring decisions stay with people.</p>
        <div className="mt-4"><Link to="/ai"><Button>Open AI workspace</Button></Link></div>
      </div>
      <div className="grid gap-4 xl:grid-cols-3">
        <Card className="xl:col-span-2">
          <b>Action center</b>
          <p className="mb-4 mt-1 text-sm text-muted">Approvals waiting in your inbox</p>
          <QueryState query={approvals}>
            {(approvals.data || []).slice(0, 6).length === 0 && <p className="text-sm text-muted">No pending approvals for this role.</p>}
            <div className="space-y-3">
              {(approvals.data || []).slice(0, 6).map((row) => (
                <div key={String(row.id)} className="flex flex-wrap items-center gap-3 rounded-xl bg-canvas p-3">
                  <div className="flex-1">
                    <b className="text-sm">{cell(row.module)} · {cell(row.entity_type)}</b>
                    <p className="text-xs text-muted">Step {cell(row.current_step)} · {cell(row.status)}</p>
                  </div>
                  <Status value={row.status} />
                </div>
              ))}
            </div>
          </QueryState>
        </Card>
        <Card>
          <b>Signed in as</b>
          <p className="mt-2 text-sm">{user?.name}</p>
          <p className="text-xs text-muted">{user?.email}</p>
          <div className="mt-3 flex flex-wrap gap-1">{user?.roles.map((role) => <Badge key={role}>{role.replaceAll("_", " ")}</Badge>)}</div>
          <p className="mt-4 text-xs text-muted">Scope: {user?.scope_type.replaceAll("_", " ")}</p>
        </Card>
      </div>
    </section>
  );
}
