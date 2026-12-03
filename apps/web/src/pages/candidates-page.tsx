import { useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { Briefcase, Mail, Phone, Plus, Search } from "lucide-react";
import { api } from "../lib/api";
import { can } from "../lib/rbac";
import { useSession } from "../stores/session";
import { asRows, cell } from "../lib/demo";
import { Badge, BarList, Button, Card, Empty, Kpi, PageHeader, inputClass } from "../components/ui";
import { Status } from "../components/status-badge";
import { QueryState } from "../components/query-state";
import { Avatar, MiniBars, PipelineBoard } from "../components/charts";

type Insights = {
  totals?: Record<string, unknown>;
  pipeline?: Record<string, unknown>[];
  scores?: Record<string, unknown>;
  parsing?: Record<string, unknown>;
};

const FLOW = ["applied", "screening", "shortlisted", "interview", "selected", "hold", "rejected", "hired"];
const filterClass = "rounded-full border border-line bg-white px-3 py-2 text-sm font-semibold text-ink outline-none focus:border-primary dark:border-[#344052] dark:bg-[#172131]";

function fitTone(score: unknown) {
  const value = Number(score);
  if (!Number.isFinite(value) || value <= 0) return "blue" as const;
  if (value >= 80) return "green" as const;
  if (value >= 60) return "blue" as const;
  return "amber" as const;
}

function unique(rows: Record<string, unknown>[], key: string) {
  return [...new Set(rows.map((row) => String(row[key] || "").trim()).filter((item) => item && item !== "—"))].sort();
}

export function Candidates() {
  const user = useSession((state) => state.user);
  const [q, setQ] = useState("");
  const [status, setStatus] = useState("all");
  const [source, setSource] = useState("all");
  const query = useQuery({ queryKey: ["/api/v1/candidates/insights"], queryFn: () => api<Insights>("/api/v1/candidates/insights") });
  const people = useQuery({
    queryKey: ["/api/v1/candidates", q],
    queryFn: () => api<unknown>(`/api/v1/candidates?page_size=50${q ? `&q=${encodeURIComponent(q)}` : ""}`),
  });
  const applications = useQuery({ queryKey: ["/api/v1/applications"], queryFn: () => api<unknown>("/api/v1/applications") });
  const data = query.data;
  const peopleRows = asRows(people.data);
  const sources = unique(peopleRows, "source");
  const filteredPeople = useMemo(() => peopleRows.filter((row) => {
    if (status !== "all" && String(row.status) !== status) return false;
    if (source !== "all" && cell(row.source) !== source) return false;
    return true;
  }), [peopleRows, status, source]);
  const appRows = asRows(applications.data).filter((row) => {
    if (!q.trim()) return true;
    const haystack = `${row.full_name || ""} ${row.email || ""} ${row.title || ""}`.toLowerCase();
    return haystack.includes(q.trim().toLowerCase());
  });
  const pipeline = FLOW.map((stage) => {
    const row = (data?.pipeline || []).find((item) => String(item.stage) === stage);
    return { label: stage.replaceAll("_", " "), value: Number(row?.total || 0) };
  });
  const scoreItems = [
    { label: "Strong 80+", value: Number(data?.scores?.strong_fit || 0) },
    { label: "Moderate", value: Number(data?.scores?.moderate_fit || 0) },
    { label: "Weak", value: Number(data?.scores?.weak_fit || 0) },
  ];
  const columns = FLOW.map((stage) => ({
    id: stage,
    title: stage.replaceAll("_", " "),
    rows: appRows.filter((row) => String(row.stage || "applied") === stage),
  }));
  return (
    <section className="space-y-5">
      <PageHeader
        title="Talent pool"
        subtitle="Search the pool in detail, then move people across the hiring pipeline. Scores stay advisory."
        actions={can(user, "recruitment.candidate.create") ? <Link to="/candidates/new"><Button><Plus className="h-4 w-4" /> Add candidate</Button></Link> : undefined}
      />
      <QueryState query={query}>
        <div className="grid grid-cols-2 gap-3 xl:grid-cols-5">
          <Kpi label="Talent pool" value={cell(data?.totals?.candidates)} hint={`${cell(data?.totals?.active)} active`} />
          <Kpi label="Hired" value={cell(data?.totals?.hired)} />
          <Kpi label="Average fit" value={data?.scores?.average_score == null ? "—" : `${cell(data.scores.average_score)}%`} hint={`${cell(data?.scores?.scored)} scored`} />
          <Kpi label="Needs review" value={cell(data?.parsing?.needs_review)} hint="Parsed resumes waiting" />
          <Kpi label="Parse failures" value={cell(data?.parsing?.failed)} />
        </div>
        <div className="grid gap-4 lg:grid-cols-3">
          <Card className="lg:col-span-2">
            <b>Hiring flow</b>
            <p className="mb-3 mt-1 text-sm text-muted">Applications by pipeline stage</p>
            <MiniBars items={pipeline} empty="No applications in the pipeline yet." />
          </Card>
          <Card>
            <b>JD fit mix</b>
            <p className="mb-3 mt-1 text-sm text-muted">Latest match band per application</p>
            <BarList items={scoreItems} empty="Run a JD fit from a candidate profile." />
          </Card>
        </div>
        <Card>
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div>
              <b>Candidate search</b>
              <p className="mt-1 text-sm text-muted">Name, email, or phone. Open a profile for the semantic match screen.</p>
            </div>
            <p className="text-sm font-semibold text-ink">{filteredPeople.length} {filteredPeople.length === 1 ? "result" : "results"}</p>
          </div>
          <div className="mt-4 flex flex-wrap items-center gap-2">
            <label className="relative min-w-[16rem] flex-1">
              <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-muted" />
              <input className={`${inputClass} pl-9`} placeholder="Search name, email, or phone" value={q} onChange={(event) => setQ(event.target.value)} />
            </label>
            <select className={filterClass} value={status} onChange={(event) => setStatus(event.target.value)} aria-label="Status">
              <option value="all">All status</option>
              {["active", "hired", "withdrawn", "archived"].map((item) => <option key={item} value={item}>{item.replaceAll("_", " ")}</option>)}
            </select>
            <select className={filterClass} value={source} onChange={(event) => setSource(event.target.value)} aria-label="Source">
              <option value="all">All sources</option>
              {sources.map((item) => <option key={item} value={item}>{item}</option>)}
            </select>
          </div>
          <div className="mt-4 space-y-3">
            {people.isLoading ? <p className="text-sm text-muted">Loading candidates…</p> : null}
            {filteredPeople.map((row) => (
              <Link key={String(row.id)} to={"/candidates/" + row.id} className="flex flex-col gap-3 rounded-2xl border border-line bg-[#FBFBFE] p-4 transition hover:border-[#C9C2FF] hover:shadow-card dark:border-[#344052] dark:bg-[#1B2432] sm:flex-row sm:items-center">
                <Avatar name={row.full_name} />
                <div className="min-w-0 flex-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <b className="text-ink">{cell(row.full_name)}</b>
                    <Status value={row.status} />
                    {row.latest_score != null ? <Badge tone={fitTone(row.latest_score)}>{cell(row.latest_score)}% fit</Badge> : <Badge>Not scored</Badge>}
                  </div>
                  <div className="mt-1 flex flex-wrap gap-x-4 gap-y-1 text-sm text-muted">
                    <span className="inline-flex items-center gap-1.5"><Mail className="h-3.5 w-3.5" />{cell(row.email)}</span>
                    <span className="inline-flex items-center gap-1.5"><Phone className="h-3.5 w-3.5" />{cell(row.phone)}</span>
                    <span className="inline-flex items-center gap-1.5"><Briefcase className="h-3.5 w-3.5" />{cell(row.job_title)}</span>
                  </div>
                  <p className="mt-1 text-xs text-muted">
                    {row.total_experience ? `${cell(row.total_experience)} yrs` : "Experience not on file"}
                    {row.stage ? ` · ${cell(row.stage)}` : ""}
                    {row.source ? ` · Source ${cell(row.source)}` : ""}
                  </p>
                </div>
                <span className="text-sm font-semibold text-primary">View profile →</span>
              </Link>
            ))}
            {!people.isLoading && !filteredPeople.length ? (
              <Empty title="No candidates match this search" body="Clear a filter or add a candidate. Attach a resume on the profile to extract skills." />
            ) : null}
          </div>
        </Card>
        <div>
          <div className="mb-3 flex flex-wrap items-end justify-between gap-2">
            <div>
              <h2 className="text-lg font-extrabold text-ink">Talent pipeline</h2>
              <p className="text-sm text-muted">Applications by hiring stage. Open a card for the match screen.</p>
            </div>
          </div>
          <QueryState query={applications}>
            <PipelineBoard
              columns={columns}
              renderCard={(row) => (
                <Link to={"/candidates/" + row.candidate_id} className="flex gap-3 rounded-xl border border-line bg-[#FBFBFE] p-3 transition hover:border-[#C9C2FF] hover:shadow-card dark:border-[#344052] dark:bg-[#151b2c]">
                  <Avatar name={row.full_name} />
                  <div className="min-w-0">
                    <b className="block truncate text-sm">{cell(row.full_name)}</b>
                    <p className="truncate text-xs text-muted">{cell(row.title)}</p>
                    <p className="mt-1 text-[11px] font-bold text-primary">{row.latest_score == null ? "Not scored" : `${cell(row.latest_score)}% fit`}</p>
                  </div>
                </Link>
              )}
            />
          </QueryState>
        </div>
      </QueryState>
    </section>
  );
}
