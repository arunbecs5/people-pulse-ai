import { Link } from "react-router-dom";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "../lib/api";
import { cell } from "../lib/demo";
import { can } from "../lib/rbac";
import { useSession } from "../stores/session";
import { Button, Card, DataTable, Kpi, PageHeader } from "../components/ui";
import { Status } from "../components/status-badge";
import { QueryState } from "../components/query-state";
import { useRows } from "../hooks/use-rows";

export function Workspace() {
  const user = useSession((state) => state.user);
  const client = useQueryClient();
  const profile = useQuery({ queryKey: ["/api/v1/employees/me"], queryFn: () => api<Record<string, unknown>>("/api/v1/employees/me") });
  const balances = useRows("/api/v1/leave/balances");
  const leave = useRows("/api/v1/leave/requests");
  const attendance = useRows("/api/v1/attendance");
  const notifications = useRows("/api/v1/notifications");
  const approvals = useRows(can(user, "leave.approve", "attendance.approve") ? "/api/v1/approvals" : null);
  const data = profile.data;
  const today = attendance.data?.find((row) => String(row.work_date || "").startsWith(new Date().toISOString().slice(0, 10)));
  const pendingLeave = (leave.data || []).filter((row) => String(row.status).includes("pending")).length;
  return (
    <section className="space-y-5">
      <PageHeader
        title={data ? `Welcome, ${cell(data.first_name)}` : "Employee Workspace"}
        subtitle="Self-service attendance, leave, skills, and tasks for the signed-in employee."
        actions={<Link to="/me" className="text-sm font-semibold text-primary">Open my profile</Link>}
      />
      <QueryState query={profile}>
        <div className="grid grid-cols-2 gap-3 xl:grid-cols-4">
          <Kpi label="Today" value={today ? cell(today.status) : "No punch"} hint={today ? `${cell(today.check_in)} – ${cell(today.check_out)}` : "Check in from Attendance"} />
          <Kpi label="Leave types" value={(balances.data || []).length} hint={`${pendingLeave} requests waiting`} />
          <Kpi label="Skills" value={Array.isArray(data?.skills) ? (data.skills as unknown[]).length : 0} hint="Confirmed profile skills" />
          <Kpi label="Notifications" value={(notifications.data || []).length} hint="In-app inbox" />
        </div>
      </QueryState>
      <div className="soft-banner rounded-2xl px-6 py-5">
        <span className="text-xs font-bold uppercase tracking-widest text-[#4038B8]">Ask PeoplePulse</span>
        <h2 className="mt-2 text-xl font-bold text-ink">Apply leave, check attendance, or update skills in natural language</h2>
        <p className="mt-1 text-sm text-[#4038B8]">Writes still go through domain APIs and the configured approval workflow.</p>
        <div className="mt-4"><Link to="/ai"><Button>Open AI workspace</Button></Link></div>
      </div>
      <div className="grid gap-4 lg:grid-cols-2">
        <Card>
          <b>Quick actions</b>
          <div className="mt-3 flex flex-wrap gap-2">
            <Link to="/attendance"><Button>Attendance</Button></Link>
            <Link to="/leave"><Button kind="secondary">Leave</Button></Link>
            <Link to="/me"><Button kind="secondary">Resume & skills</Button></Link>
            {can(user, "employee.read_team") ? <Link to="/team"><Button kind="secondary">My team</Button></Link> : null}
          </div>
        </Card>
        <Card>
          <b>Employment</b>
          <p className="mt-2 text-sm">{cell(data?.designation)} · {cell(data?.department)}</p>
          <p className="text-sm text-muted">Manager {cell(data?.manager_name)} · {cell(data?.employee_code)}</p>
        </Card>
      </div>
      <h2 className="text-sm font-bold">My leave requests</h2>
      <QueryState query={leave}>
        <DataTable rows={(leave.data || []).slice(0, 6)} columns={[
          { key: "leave_type", label: "Type", render: (row) => cell(row.leave_type) },
          { key: "start_date", label: "Dates", render: (row) => `${cell(row.start_date)} – ${cell(row.end_date)}` },
          { key: "status", label: "Status", render: (row) => <Status value={row.status} /> },
        ]} emptyTitle="No leave requests" emptyBody="Apply from Leave Management or ask the AI workspace." />
      </QueryState>
      <h2 className="text-sm font-bold">Notifications</h2>
      <QueryState query={notifications}>
        <DataTable rows={(notifications.data || []).slice(0, 8)} columns={[
          { key: "title", label: "Title", render: (row) => cell(row.title || row.subject) },
          { key: "body", label: "Message", render: (row) => cell(row.body || row.message) },
          { key: "id", label: "Read", render: (row) => <Button kind="secondary" onClick={async () => { await api("/api/v1/notifications/" + row.id + "/read", { method: "POST" }); await client.invalidateQueries({ queryKey: ["/api/v1/notifications"] }); }}>Mark read</Button> },
        ]} emptyTitle="No notifications" emptyBody="Approvals, interviews, and leave updates appear here." />
      </QueryState>
      {approvals.data ? (
        <>
          <h2 className="text-sm font-bold">Pending approvals</h2>
          <DataTable rows={(approvals.data || []).slice(0, 6)} columns={[
            { key: "module", label: "Module", render: (row) => cell(row.module) },
            { key: "entity_type", label: "Entity", render: (row) => cell(row.entity_type) },
            { key: "status", label: "Status", render: (row) => <Status value={row.status} /> },
          ]} emptyTitle="No approvals waiting" emptyBody="Team leave and regularization requests land in Policies & Approvals." />
        </>
      ) : null}
    </section>
  );
}
