import { FormEvent, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { api, ApiError } from "../lib/api";
import { cell } from "../lib/demo";
import { can } from "../lib/rbac";
import { useSession } from "../stores/session";
import { Button, Card, DataTable, ErrorNote, PageHeader, Tabs, inputClass } from "../components/ui";
import { MarkdownBody } from "../components/markdown";
import { Breadcrumb, PipelineBoard, PipelineCard } from "../components/charts";
import { Status } from "../components/status-badge";
import { QueryState } from "../components/query-state";

type JobDetail = Record<string, unknown> & {
  applications?: Record<string, unknown>[];
  skills?: Record<string, unknown>[];
  versions?: Record<string, unknown>[];
  pipeline?: Record<string, unknown>[];
  approvals?: Record<string, unknown>[];
};

export function JobDetail() {
  const { jobId } = useParams();
  const user = useSession((state) => state.user);
  const client = useQueryClient();
  const [tab, setTab] = useState("overview");
  const [error, setError] = useState("");
  const [draft, setDraft] = useState("");
  const query = useQuery({
    queryKey: ["/api/v1/jobs", jobId],
    enabled: Boolean(jobId),
    queryFn: () => api<JobDetail>("/api/v1/jobs/" + jobId),
  });
  const job = query.data;
  async function refresh() {
    await client.invalidateQueries({ queryKey: ["/api/v1/jobs", jobId] });
    await client.invalidateQueries({ queryKey: ["/api/v1/jobs"] });
  }
  async function act(path: string, body?: Record<string, unknown>) {
    setError("");
    try {
      await api(path, { method: "POST", body: body ? JSON.stringify(body) : "{}" });
      await refresh();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "The request failed");
    }
  }
  async function saveJd(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    try {
      await api("/api/v1/jobs/" + jobId + "/descriptions", { method: "PUT", body: JSON.stringify({ content_md: draft || job?.content_md }) });
      await refresh();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not save the draft");
    }
  }
  return (
    <section className="space-y-5">
      <Breadcrumb items={[{ label: "Jobs", to: "/jobs" }, { label: cell(job?.title || "Job opening") }]} />
      <PageHeader
        title={job ? cell(job.title) : "Job opening"}
        subtitle="Requisition, description, pipeline, and approvals. Publishing still requires HR approval."
        actions={<Link to="/jobs"><Button kind="secondary">Back to jobs</Button></Link>}
      />
      {error ? <ErrorNote message={error} /> : null}
      <QueryState query={query}>
        {job ? (
          <>
            <div className="grid gap-3 md:grid-cols-4">
              <Card><div className="text-xs text-muted">Requisition</div><b>{cell(job.code)}</b></Card>
              <Card><div className="text-xs text-muted">Applicants</div><b>{cell((job.applications || []).length)}</b></Card>
              <Card><div className="text-xs text-muted">Approval</div><Status value={job.status} /></Card>
              <Card><div className="text-xs text-muted">Publication</div><Status value={job.publication_status} /></Card>
            </div>
            <div className="flex flex-wrap gap-2">
              {can(user, "recruitment.job.update") ? <Button kind="secondary" onClick={() => act("/api/v1/jobs/" + jobId + "/submit")}>Submit for approval</Button> : null}
              {can(user, "recruitment.job.approve") ? <Button kind="secondary" onClick={() => act("/api/v1/jobs/" + jobId + "/decision", { decision: "approve" })}>Approve</Button> : null}
              {can(user, "recruitment.job.publish") ? <Button onClick={() => act("/api/v1/jobs/" + jobId + "/publish")}>Publish</Button> : null}
            </div>
            <Tabs
              value={tab}
              onChange={setTab}
              tabs={[
                { id: "overview", label: "Overview" },
                { id: "jd", label: "Job description" },
                { id: "skills", label: "Required skills" },
                { id: "candidates", label: "Candidates" },
                { id: "pipeline", label: "Interview pipeline" },
                { id: "approvals", label: "Approvals" },
              ]}
            />
            {tab === "overview" ? (
              <Card>
                <div className="grid gap-3 md:grid-cols-2 text-sm">
                  <div>Department<br /><b>{cell(job.department)}</b></div>
                  <div>Employment<br /><b>{cell(job.employment_type)}</b></div>
                  <div>Location<br /><b>{cell(job.location_text)}</b></div>
                  <div>Experience<br /><b>{cell(job.experience_min)} – {cell(job.experience_max)}</b></div>
                  <div>Openings<br /><b>{cell(job.openings)}</b></div>
                  <div>Priority<br /><b>{cell(job.priority)}</b></div>
                </div>
                <p className="mt-4 text-sm text-muted">{cell(job.responsibilities)}</p>
              </Card>
            ) : null}
            {tab === "jd" ? (
              <form onSubmit={saveJd} className="space-y-3">
                {job.content_md ? (
                  <div className="rounded-2xl border border-line bg-[#F8F7FF] p-4 dark:bg-[#171F2E]">
                    <MarkdownBody markdown={String(draft || job.content_md)} />
                  </div>
                ) : null}
                <textarea className={inputClass} rows={12} defaultValue={String(job.content_md || "")} onChange={(event) => setDraft(event.target.value)} />
                <p className="text-xs text-muted">AI drafts stay editable. Saving does not publish the role.</p>
                {can(user, "recruitment.job.update") ? <Button type="submit">Save draft</Button> : null}
              </form>
            ) : null}
            {tab === "skills" ? (
              <DataTable rows={job.skills || []} columns={[
                { key: "skill_name", label: "Skill", render: (row) => cell(row.skill_name) },
                { key: "requirement", label: "Requirement", render: (row) => cell(row.requirement) },
              ]} emptyTitle="No skills listed" emptyBody="Add required and preferred skills when creating the requisition." />
            ) : null}
            {tab === "candidates" ? (
              <DataTable rows={job.applications || []} columns={[
                { key: "full_name", label: "Candidate", render: (row) => <Link className="font-semibold text-primary" to={"/candidates/" + row.candidate_id}>{cell(row.full_name)}</Link> },
                { key: "stage", label: "Stage", render: (row) => <Status value={row.stage} /> },
                { key: "latest_score", label: "Match", render: (row) => cell(row.latest_score) },
                { key: "id", label: "Actions", render: (row) => (
                  <div className="flex flex-wrap gap-2">
                    <Button kind="secondary" onClick={() => act("/api/v1/applications/" + row.id + "/match")}>Score</Button>
                    <Button kind="secondary" onClick={() => act("/api/v1/applications/" + row.id + "/stage", { stage: "shortlisted" })}>Shortlist</Button>
                    <Button kind="secondary" onClick={() => act("/api/v1/applications/" + row.id + "/stage", { stage: "hold" })}>Hold</Button>
                    <Button kind="danger" onClick={() => act("/api/v1/applications/" + row.id + "/stage", { stage: "rejected" })}>Reject</Button>
                  </div>
                ) },
              ]} emptyTitle="No applicants yet" emptyBody="Upload resumes or create a candidate and associate them with this job." />
            ) : null}
            {tab === "pipeline" ? (
              <PipelineBoard
                columns={Array.from(new Set((job.applications || []).map((item) => String(item.stage || "applied")))).map((stage) => ({
                  id: stage,
                  title: stage.replaceAll("_", " "),
                  rows: (job.applications || []).filter((item) => String(item.stage || "applied") === stage),
                }))}
                renderCard={(row) => (
                  <PipelineCard
                    to={"/candidates/" + row.candidate_id}
                    title={cell(row.full_name)}
                    subtitle={row.latest_score == null ? "Not scored" : `${cell(row.latest_score)}% fit`}
                    meta={cell(row.stage)}
                  />
                )}
              />
            ) : null}
            {tab === "approvals" ? (
              <DataTable rows={job.approvals || []} columns={[
                { key: "status", label: "Status", render: (row) => <Status value={row.status} /> },
                { key: "current_step", label: "Step", render: (row) => cell(row.current_step) },
                { key: "created_at", label: "Opened", render: (row) => cell(row.created_at) },
              ]} emptyTitle="No approval requests" emptyBody="Submit the job description to open the publication workflow." />
            ) : null}
          </>
        ) : null}
      </QueryState>
    </section>
  );
}
