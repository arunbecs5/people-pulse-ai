import { useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { ArrowDownUp, Briefcase, Building2, CalendarDays, LayoutGrid, List, MapPin, Plus } from "lucide-react";
import { cell } from "../lib/demo";
import { can } from "../lib/rbac";
import { useSession } from "../stores/session";
import { Badge, Button, Empty, PageHeader } from "../components/ui";
import { useRows } from "../hooks/use-rows";
import { QueryState } from "../components/query-state";

const filterClass = "rounded-full border border-line bg-white px-3 py-2 text-sm font-semibold text-ink outline-none focus:border-primary dark:border-[#344052] dark:bg-[#172131]";

function listingStatus(row: Record<string, unknown>) {
  const status = String(row.status || "");
  if (status === "closed" || status === "rejected") return "Closed";
  if (status === "pending_approval") return "Hold";
  if (row.publication_status === "published") return "Open";
  if (status === "approved") return "Open";
  return "Draft";
}

function employmentLabel(value: unknown) {
  const text = String(value || "").toLowerCase();
  if (text === "full_time") return "Fulltime";
  if (text === "part_time") return "Part time";
  if (text === "intern") return "Internship";
  if (text === "contract") return "Contract";
  return cell(value);
}

function workMode(row: Record<string, unknown>) {
  const text = `${row.location_text || ""} ${row.employment_type || ""}`.toLowerCase();
  if (text.includes("hybrid")) return "Hybrid";
  if (text.includes("remote")) return "Remote";
  return "Onsite";
}

function prettyDate(value: unknown) {
  const text = String(value || "");
  const date = new Date(text);
  if (Number.isNaN(date.getTime())) return "—";
  return date.toLocaleDateString(undefined, { month: "long", day: "numeric", year: "numeric" });
}

function unique(rows: Record<string, unknown>[], key: string) {
  return [...new Set(rows.map((row) => String(row[key] || "").trim()).filter((item) => item && item !== "—"))].sort();
}

function PipelineStat({ label, value }: { label: string; value: number }) {
  return (
    <div className="rounded-xl bg-[#F6F7FB] px-2 py-2.5 text-center dark:bg-[#202B3A]">
      <div className="text-lg font-extrabold text-ink">{value}</div>
      <div className="mt-0.5 text-[10px] font-semibold text-muted">{label}</div>
    </div>
  );
}

function JobCard({ row, layout }: { row: Record<string, unknown>; layout: "grid" | "list" }) {
  const status = listingStatus(row);
  const tone = status === "Open" ? "green" : status === "Closed" ? "red" : status === "Hold" ? "amber" : "blue";
  const stats = (
    <div className={`grid grid-cols-4 gap-2 ${layout === "list" ? "md:max-w-lg" : ""}`}>
      <PipelineStat label="To Recruit" value={Number(row.openings || 0)} />
      <PipelineStat label="In Pipeline" value={Number(row.pipeline_count || 0)} />
      <PipelineStat label="Hired" value={Number(row.hired_count || row.selected_count || 0)} />
      <PipelineStat label="Rejected" value={Number(row.rejected_count || 0)} />
    </div>
  );
  return (
    <article className={`rounded-2xl border border-line bg-white p-5 shadow-card dark:border-[#344052] dark:bg-[#1B2432] ${layout === "list" ? "flex flex-col gap-4 lg:flex-row lg:items-center" : ""}`}>
      <div className="min-w-0 flex-1">
        <div className="flex items-start justify-between gap-2">
          <Badge tone={tone}>{status}</Badge>
        </div>
        <h2 className="mt-3 text-lg font-extrabold tracking-tight text-ink">
          <Link className="hover:text-primary" to={"/jobs/" + row.id}>{cell(row.title)}</Link>
        </h2>
        <div className="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-sm text-muted">
          <span className="inline-flex items-center gap-1.5"><Briefcase className="h-3.5 w-3.5" />{employmentLabel(row.employment_type)}</span>
          <span className="inline-flex items-center gap-1.5"><MapPin className="h-3.5 w-3.5" />{cell(row.location_text)}</span>
        </div>
        <div className="mt-1 flex flex-wrap gap-x-4 gap-y-1 text-sm text-muted">
          <span className="inline-flex items-center gap-1.5"><Building2 className="h-3.5 w-3.5" />{workMode(row)}</span>
          <span className="inline-flex items-center gap-1.5"><CalendarDays className="h-3.5 w-3.5" />{prettyDate(row.created_at)}</span>
        </div>
        {layout === "grid" ? <div className="mt-4">{stats}</div> : null}
        <div className={`mt-4 flex flex-wrap items-center gap-3 ${layout === "list" ? "lg:mt-3" : ""}`}>
          <Link to={"/jobs/" + row.id}><Button kind="secondary">Edit job</Button></Link>
          <Link to={"/jobs/" + row.id} className="text-sm font-semibold text-primary">View details →</Link>
        </div>
      </div>
      {layout === "list" ? <div className="w-full lg:w-[28rem]">{stats}</div> : null}
    </article>
  );
}

export function Jobs() {
  const user = useSession((state) => state.user);
  const query = useRows("/api/v1/jobs?page_size=50");
  const rows = query.data || [];
  const [view, setView] = useState<"grid" | "list">("grid");
  const [department, setDepartment] = useState("all");
  const [location, setLocation] = useState("all");
  const [category, setCategory] = useState("all");
  const [sort, setSort] = useState("newest");
  const [period, setPeriod] = useState("all");
  const departments = unique(rows, "department");
  const locations = unique(rows, "location_text");
  const filtered = useMemo(() => {
    const now = Date.now();
    const week = 7 * 24 * 60 * 60 * 1000;
    const list = rows.filter((row) => {
      if (department !== "all" && cell(row.department) !== department) return false;
      if (location !== "all" && cell(row.location_text) !== location) return false;
      if (category !== "all" && listingStatus(row) !== category) return false;
      const created = new Date(String(row.created_at || "")).getTime();
      if (period === "week" && Number.isFinite(created) && now - created > week) return false;
      if (period === "month" && Number.isFinite(created)) {
        const date = new Date(created);
        const today = new Date();
        if (date.getMonth() !== today.getMonth() || date.getFullYear() !== today.getFullYear()) return false;
      }
      return true;
    });
    return list.sort((a, b) => {
      if (sort === "az") return cell(a.title).localeCompare(cell(b.title));
      if (sort === "za") return cell(b.title).localeCompare(cell(a.title));
      return String(b.created_at || "").localeCompare(String(a.created_at || ""));
    });
  }, [rows, department, location, category, sort, period]);
  return (
    <section className="space-y-5">
      <PageHeader
        title="Job listings"
        subtitle="Manage and oversee all job postings, ensuring that the right talent is attracted to the right roles."
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <select className={filterClass} value={period} onChange={(event) => setPeriod(event.target.value)} aria-label="Period">
              <option value="all">All time</option>
              <option value="week">Last week</option>
              <option value="month">This month</option>
            </select>
            {can(user, "recruitment.job.create") ? (
              <Link to="/jobs/new"><Button><Plus className="h-4 w-4" /> Add new jobs</Button></Link>
            ) : null}
          </div>
        }
      />
      <QueryState query={query}>
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h2 className="text-lg font-extrabold text-ink">{filtered.length} {filtered.length === 1 ? "job available" : "jobs available"}</h2>
          <div className="flex flex-wrap items-center gap-2">
            <select className={filterClass} value={department} onChange={(event) => setDepartment(event.target.value)} aria-label="Department">
              <option value="all">All department</option>
              {departments.map((item) => <option key={item} value={item}>{item}</option>)}
            </select>
            <select className={filterClass} value={location} onChange={(event) => setLocation(event.target.value)} aria-label="Location">
              <option value="all">All location</option>
              {locations.map((item) => <option key={item} value={item}>{item}</option>)}
            </select>
            <select className={filterClass} value={category} onChange={(event) => setCategory(event.target.value)} aria-label="Category">
              <option value="all">All categories</option>
              {["Open", "Hold", "Draft", "Closed"].map((item) => <option key={item} value={item}>{item}</option>)}
            </select>
            <select className={filterClass} value={sort} onChange={(event) => setSort(event.target.value)} aria-label="Sort">
              <option value="newest">Newest</option>
              <option value="az">A - Z</option>
              <option value="za">Z - A</option>
            </select>
            <span className="inline-flex items-center gap-1 text-muted"><ArrowDownUp className="h-4 w-4" /></span>
            <div className="inline-flex rounded-xl border border-line bg-white p-1 dark:border-[#344052] dark:bg-[#172131]" role="group" aria-label="Layout">
              <button
                type="button"
                className={`rounded-lg p-1.5 ${view === "grid" ? "bg-primary text-white" : "text-muted hover:bg-soft"}`}
                aria-pressed={view === "grid"}
                aria-label="Grid view"
                onClick={() => setView("grid")}
              >
                <LayoutGrid className="h-4 w-4" />
              </button>
              <button
                type="button"
                className={`rounded-lg p-1.5 ${view === "list" ? "bg-primary text-white" : "text-muted hover:bg-soft"}`}
                aria-pressed={view === "list"}
                aria-label="List view"
                onClick={() => setView("list")}
              >
                <List className="h-4 w-4" />
              </button>
            </div>
          </div>
        </div>
        {query.data && !filtered.length ? (
          <Empty title="No jobs match these filters" body="Clear a filter or add a job description from a conversation with the JD agent." />
        ) : view === "grid" ? (
          <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
            {filtered.map((row) => <JobCard key={String(row.id)} row={row} layout="grid" />)}
          </div>
        ) : (
          <div className="space-y-3">
            {filtered.map((row) => <JobCard key={String(row.id)} row={row} layout="list" />)}
          </div>
        )}
      </QueryState>
    </section>
  );
}
