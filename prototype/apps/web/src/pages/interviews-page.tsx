import { Link } from "react-router-dom";
import { useQueryClient } from "@tanstack/react-query";
import { Sparkles } from "lucide-react";
import { api } from "../lib/api";
import { cell } from "../lib/demo";
import { can } from "../lib/rbac";
import { useSession } from "../stores/session";
import { Button, Card, Kpi, PageHeader } from "../components/ui";
import { useRows } from "../hooks/use-rows";
import { Status } from "../components/status-badge";
import { QueryState } from "../components/query-state";
import { MiniBars, PipelineBoard, PipelineCard } from "../components/charts";

const COLUMNS = [
  { id: "scheduled", title: "Scheduled" },
  { id: "completed", title: "Completed" },
  { id: "cancelled", title: "Cancelled" },
];

function bucket(row: Record<string, unknown>) {
  if (row.status === "cancelled") return "cancelled";
  if (row.status === "completed") return "completed";
  return "scheduled";
}

export function Interviews() {
  const user = useSession((state) => state.user);
  const client = useQueryClient();
  const interviews = useRows("/api/v1/interviews");
  const rows = interviews.data || [];
  const prompt = "Schedule an interview tomorrow at 10:00 for the open application. Technical round with Priya Sharma.";
  const counts = COLUMNS.map((column) => ({ label: column.title, value: rows.filter((row) => bucket(row) === column.id).length }));
  return (
    <section className="space-y-5">
      <PageHeader
        title="Interview pipeline"
        subtitle="Rounds move across scheduled, awaiting feedback, and completed. New schedules are prepared by the Interview Agent and confirmed by a recruiter. There is no AI interviewer."
        actions={
          <div className="flex flex-wrap gap-2">
            {can(user, "interview.schedule") ? (
              <Link to={"/ai?agent=interview&prompt=" + encodeURIComponent(prompt)}>
                <Button><Sparkles className="h-4 w-4" /> Schedule with AI agent</Button>
              </Link>
            ) : null}
            {can(user, "interview.feedback") ? <Link to="/interviews/feedback"><Button kind="secondary">Interview feedback</Button></Link> : null}
          </div>
        }
      />
      <div className="grid grid-cols-2 gap-3 xl:grid-cols-4">
        <Kpi label="Rounds" value={rows.length} />
        <Kpi label="Scheduled" value={rows.filter((row) => row.status === "scheduled").length} />
        <Kpi label="Completed" value={rows.filter((row) => row.status === "completed").length} />
        <Kpi label="Cancelled" value={rows.filter((row) => row.status === "cancelled").length} />
      </div>
      <Card>
        <b>Volume by stage</b>
        <div className="mt-3"><MiniBars items={counts} empty="No interviews scheduled." /></div>
      </Card>
      {can(user, "interview.schedule") ? (
        <div className="soft-banner rounded-2xl px-5 py-4 text-sm text-[#4038B8]">
          Ask the Interview Agent to schedule a round. It looks up the application and panel, then waits for your confirmation before calling the interview service.
        </div>
      ) : null}
      <QueryState query={interviews}>
        <PipelineBoard
          columns={COLUMNS.map((column) => ({ ...column, rows: rows.filter((row) => bucket(row) === column.id) }))}
          renderCard={(row) => (
            <PipelineCard
              title={cell(row.candidate_name)}
              subtitle={`${cell(row.job_title)} · ${cell(row.round_name)}`}
              meta={cell(row.scheduled_start)}
              footer={
                <div className="mt-2 flex flex-wrap gap-1">
                  <Status value={row.status} />
                  {can(user, "interview.feedback") ? <Link to={"/interviews/" + row.id + "/feedback"} className="text-xs font-semibold text-primary">Feedback</Link> : null}
                  {can(user, "interview.decide") ? (
                    <>
                      <button className="text-xs font-semibold text-primary" onClick={async () => { await api("/api/v1/interviews/" + row.id + "/decision", { method: "POST", body: JSON.stringify({ decision: "advance" }) }); await client.invalidateQueries({ queryKey: ["/api/v1/interviews"] }); }}>Advance</button>
                      <button className="text-xs font-semibold text-rose-600" onClick={async () => { await api("/api/v1/interviews/" + row.id + "/decision", { method: "POST", body: JSON.stringify({ decision: "reject" }) }); await client.invalidateQueries({ queryKey: ["/api/v1/interviews"] }); }}>Reject</button>
                    </>
                  ) : null}
                  {can(user, "interview.schedule") ? <button className="text-xs font-semibold text-muted" onClick={async () => { await api("/api/v1/interviews/" + row.id + "/cancel", { method: "POST" }); await client.invalidateQueries({ queryKey: ["/api/v1/interviews"] }); }}>Cancel</button> : null}
                </div>
              }
            />
          )}
        />
      </QueryState>
    </section>
  );
}
