export const DEMO_PASSWORD = "ChangeMeNow!123";

export const DEMO_ACCOUNTS = [
  { email: "admin@peoplepulse.local", name: "PeoplePulse Admin", role: "Super Admin", sees: "Every module, including users, agents, and settings." },
  { email: "alex.morgan@peoplepulse.demo", name: "Alex Morgan", role: "Super Admin", sees: "Same as the bootstrap admin, with a named employee profile." },
  { email: "nisha.rao@peoplepulse.demo", name: "Nisha Rao", role: "Admin", sees: "Administration except role and agent configuration." },
  { email: "divya.kumar@peoplepulse.demo", name: "Divya Kumar", role: "HR", sees: "People, leave, jobs, candidates, offers, and approvals." },
  { email: "kavya.menon@peoplepulse.demo", name: "Kavya Menon", role: "Recruiter", sees: "Jobs, candidates, interviews, and AI workspace." },
  { email: "arjun.kumar@peoplepulse.demo", name: "Arjun Kumar", role: "Hiring Manager", sees: "Team directory, jobs to approve, interviews, and offers." },
  { email: "meera.iyer@peoplepulse.demo", name: "Meera Iyer", role: "Manager / Project Manager", sees: "Team attendance, leave approvals, projects, and resources." },
  { email: "priya.sharma@peoplepulse.demo", name: "Priya Sharma", role: "Employee / Interviewer", sees: "Self-service plus assigned interviews." },
  { email: "karthik.raman@peoplepulse.demo", name: "Karthik Raman", role: "Employee", sees: "Own profile, attendance, leave, and skills." },
  { email: "ravi.nair@peoplepulse.demo", name: "Ravi Nair", role: "Resource Manager", sees: "Allocations, utilization, and project staffing." },
];

export function asRows(payload: unknown): Record<string, unknown>[] {
  if (Array.isArray(payload)) return payload as Record<string, unknown>[];
  if (payload && typeof payload === "object") {
    const record = payload as Record<string, unknown>;
    if (Array.isArray(record.items)) return record.items as Record<string, unknown>[];
  }
  return payload ? [payload as Record<string, unknown>] : [];
}

export function cell(value: unknown): string {
  if (value == null || value === "") return "—";
  if (Array.isArray(value)) return value.map((item) => cell(item)).join(", ");
  if (typeof value === "boolean") return value ? "Yes" : "No";
  if (typeof value === "object") return JSON.stringify(value);
  const text = String(value);
  if (/^\d{4}-\d{2}-\d{2}T/.test(text)) return text.replace("T", " ").slice(0, 16);
  if (/^\d{4}-\d{2}-\d{2}$/.test(text)) return text;
  return text.replaceAll("_", " ");
}

export function person(row: Record<string, unknown>): string {
  const first = row.first_name || row.full_name || row.name;
  const last = row.last_name;
  if (first && last) return `${first} ${last}`;
  return cell(first || row.email);
}

export function statusTone(value: unknown): string {
  const text = String(value || "").toLowerCase();
  if (["active", "approved", "published", "present", "validated", "completed", "indexed", "indexed_fts", "reachable", "available", "open", "hired", "selected", "shortlisted"].includes(text)) return "green";
  if (["pending", "pending_manager", "pending_hr", "pending_approval", "late", "proposed", "draft", "scheduled", "queued", "running", "summarizing", "not_configured", "unsupported", "hold", "screening", "interview"].includes(text)) return "amber";
  if (["rejected", "absent", "failed", "withdrawn", "on_leave", "unreachable", "closed", "archived"].includes(text)) return "red";
  return "blue";
}
