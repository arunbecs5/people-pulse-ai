import { ReactNode } from "react";
import { Link } from "react-router-dom";
import { cell } from "../lib/demo";

export function initials(name: unknown) {
  const parts = String(name || "").trim().split(/\s+/).filter(Boolean);
  return ((parts[0]?.[0] || "") + (parts[1]?.[0] || "")).toUpperCase() || "PP";
}

export function Avatar({ name, tone = "primary" }: { name: unknown; tone?: "primary" | "green" | "amber" }) {
  const colors = {
    primary: "bg-[#6D5EF6] text-white",
    green: "bg-emerald-500 text-white",
    amber: "bg-amber-500 text-white",
  };
  return <span className={`grid h-11 w-11 shrink-0 place-items-center rounded-full text-sm font-bold ${colors[tone]}`}>{initials(name)}</span>;
}

export function Breadcrumb({ items }: { items: { label: string; to?: string }[] }) {
  return (
    <nav className="mb-2 flex flex-wrap items-center gap-1 text-sm text-muted">
      {items.map((item, index) => (
        <span key={item.label} className="flex items-center gap-1">
          {index > 0 ? <span>›</span> : null}
          {item.to ? <Link className="hover:text-primary" to={item.to}>{item.label}</Link> : <span className={index === items.length - 1 ? "font-semibold text-ink" : ""}>{item.label}</span>}
        </span>
      ))}
    </nav>
  );
}

export function DonutScore({ value, caption }: { value: number; caption?: string }) {
  const pct = Math.max(0, Math.min(100, Number.isFinite(value) ? value : 0));
  const radius = 54;
  const circumference = 2 * Math.PI * radius;
  const offset = circumference * (1 - pct / 100);
  const label = pct >= 80 ? "Excellent match" : pct >= 60 ? "Moderate match" : pct > 0 ? "Weak match" : "Not scored";
  return (
    <div className="relative grid h-[9.5rem] w-[9.5rem] place-items-center">
      <svg viewBox="0 0 140 140" className="h-[9.5rem] w-[9.5rem] -rotate-90">
        <circle cx="70" cy="70" r={radius} fill="none" stroke="#EEE9FF" strokeWidth="14" />
        <circle cx="70" cy="70" r={radius} fill="none" stroke="#6D5EF6" strokeWidth="14" strokeLinecap="round" strokeDasharray={circumference} strokeDashoffset={offset} />
      </svg>
      <div className="absolute text-center">
        <div className="text-3xl font-extrabold text-ink">{pct ? `${Math.round(pct)}%` : "—"}</div>
        <div className="text-[10px] font-bold uppercase tracking-wide text-emerald-600">{caption || label}</div>
      </div>
    </div>
  );
}

export function MeterBar({ label, hint, value, max = 100 }: { label: string; hint?: string; value: number; max?: number }) {
  const pct = Math.max(0, Math.min(100, max ? (value / max) * 100 : value));
  return (
    <div>
      <div className="flex items-start justify-between gap-3 text-sm">
        <div>
          <b>{label}</b>
          {hint ? <p className="text-xs text-muted">{hint}</p> : null}
        </div>
        <b className="text-primary">{Math.round(value)}%</b>
      </div>
      <div className="mt-1.5 h-2 overflow-hidden rounded-full bg-[#EEE9FF]">
        <div className="h-2 rounded-full bg-gradient-to-r from-[#8B7CFF] to-[#5C4DFF]" style={{ width: `${pct}%` }} />
      </div>
    </div>
  );
}

export function SkillOverlap({ name, matched, value }: { name: string; matched: boolean; value: number }) {
  return (
    <div className="grid grid-cols-[6.5rem_1fr_2.4rem] items-center gap-2 text-sm">
      <span className="truncate">{name}</span>
      <div className="h-2 overflow-hidden rounded-full bg-[#EEE9FF]">
        <div className={`h-2 rounded-full ${matched ? "bg-[#6D5EF6]" : "bg-rose-400"}`} style={{ width: `${Math.max(8, Math.min(100, value))}%` }} />
      </div>
      <b className="text-right text-xs">{Math.round(value)}%</b>
    </div>
  );
}

const STAGE_DOT: Record<string, string> = {
  applied: "bg-[#6D5EF6]",
  screening: "bg-sky-500",
  shortlisted: "bg-violet-500",
  interview: "bg-indigo-500",
  selected: "bg-emerald-500",
  hired: "bg-emerald-600",
  hold: "bg-amber-500",
  rejected: "bg-rose-500",
  scheduled: "bg-[#6D5EF6]",
  completed: "bg-emerald-500",
  cancelled: "bg-slate-400",
  draft: "bg-slate-400",
  pending_approval: "bg-amber-500",
  approved: "bg-emerald-500",
  closed: "bg-rose-500",
};

export function PipelineBoard({
  columns,
  renderCard,
}: {
  columns: { id: string; title: string; rows: Record<string, unknown>[] }[];
  renderCard: (row: Record<string, unknown>) => ReactNode;
}) {
  return (
    <div className="pipeline-scroll flex gap-3 overflow-x-auto pb-2">
      {columns.map((column) => (
        <div key={column.id} className="flex min-h-[22rem] min-w-[240px] flex-1 flex-col rounded-2xl border border-line bg-white p-3 shadow-card dark:border-[#344052] dark:bg-[#1B2432]">
          <div className="mb-3 flex items-center justify-between gap-2">
            <div className="flex min-w-0 items-center gap-2">
              <span className={`h-2.5 w-2.5 shrink-0 rounded-full ${STAGE_DOT[column.id] || "bg-[#6D5EF6]"}`} />
              <b className="truncate text-sm capitalize">{column.title}</b>
            </div>
            <span className="grid h-6 min-w-6 place-items-center rounded-full bg-[#EEE9FF] px-1.5 text-[11px] font-bold text-primary dark:bg-[#2a2548]">{column.rows.length}</span>
          </div>
          <div className="min-h-0 flex-1 space-y-2 overflow-y-auto">
            {column.rows.length ? column.rows.map((row) => <div key={String(row.id || column.id + cell(row.full_name))}>{renderCard(row)}</div>) : (
              <div className="grid h-full min-h-[8rem] place-items-center rounded-xl border border-dashed border-line bg-[#F7F8FC] text-xs text-muted dark:border-[#344052] dark:bg-[#151b2c]">None yet</div>
            )}
          </div>
        </div>
      ))}
    </div>
  );
}

export function PipelineCard({ title, subtitle, meta, to, footer }: { title: string; subtitle?: string; meta?: string; to?: string; footer?: ReactNode }) {
  const body = (
    <div className="rounded-xl border border-line bg-[#FBFBFE] p-3 transition hover:border-[#C9C2FF] hover:shadow-card dark:border-[#344052] dark:bg-[#1B2432]">
      <b className="block text-sm">{title}</b>
      {subtitle ? <p className="mt-0.5 text-xs text-muted">{subtitle}</p> : null}
      {meta ? <p className="mt-1 text-[11px] font-semibold text-primary">{meta}</p> : null}
      {footer}
    </div>
  );
  return to ? <Link to={to}>{body}</Link> : body;
}

export function MiniBars({ items, empty = "No data yet" }: { items: { label: string; value: number }[]; empty?: string }) {
  if (!items.length) return <p className="text-sm text-muted">{empty}</p>;
  const max = Math.max(...items.map((item) => item.value), 1);
  return (
    <div className="flex h-40 items-end gap-2">
      {items.map((item) => (
        <div key={item.label} className="flex min-w-0 flex-1 flex-col items-center gap-2">
          <div className="flex h-28 w-full items-end rounded-t-lg bg-[#EEE9FF]">
            <div className="w-full rounded-t-lg bg-gradient-to-t from-[#5C4DFF] to-[#9A91FF]" style={{ height: `${Math.round((item.value / max) * 100)}%` }} title={`${item.label}: ${item.value}`} />
          </div>
          <span className="w-full truncate text-center text-[10px] font-semibold uppercase tracking-wide text-muted">{item.label}</span>
          <b className="text-xs">{item.value}</b>
        </div>
      ))}
    </div>
  );
}
