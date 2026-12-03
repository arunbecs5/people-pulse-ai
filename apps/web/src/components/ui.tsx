import { ReactNode, useEffect, useState } from "react";

export function Button({ children, onClick, kind = "primary", type = "button", disabled = false }: { children: ReactNode; onClick?: () => void; kind?: "primary" | "secondary" | "danger"; type?: "button" | "submit"; disabled?: boolean }) {
  const styles = kind === "primary"
    ? "bg-primary text-white shadow-sm hover:bg-[#4b3ef0]"
    : kind === "danger"
      ? "border border-rose-200 bg-white text-rose-600 hover:bg-rose-50"
      : "border border-line bg-white text-[#4B43C8] hover:bg-soft dark:border-[#344052] dark:bg-[#292B55] dark:text-[#C7C3FF]";
  return (
    <button type={type} disabled={disabled} onClick={onClick} className={`inline-flex items-center justify-center gap-1.5 rounded-xl px-3.5 py-2 text-sm font-semibold disabled:opacity-50 ${styles}`}>
      {children}
    </button>
  );
}

export function Field({ label, children }: { label: string; children: ReactNode }) {
  return (
    <label className="block text-sm font-semibold text-[#344054] dark:text-slate-200">
      {label}
      <div className="mt-1.5">{children}</div>
    </label>
  );
}

export const inputClass = "w-full rounded-[11px] border border-line bg-white px-3 py-2.5 text-[15px] text-ink outline-none focus:border-primary dark:border-[#344052] dark:bg-[#172131] dark:text-slate-100";

export function Modal({ title, description, children, onClose, onConfirm, confirmLabel = "Save / Confirm" }: { title: string; description?: string; children: ReactNode; onClose: () => void; onConfirm?: () => void; confirmLabel?: string }) {
  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-[rgba(24,34,48,.22)] p-4 backdrop-blur-sm" onClick={(event) => event.target === event.currentTarget && onClose()}>
      <div role="dialog" aria-modal="true" aria-labelledby="dialog-title" className="glass max-h-[88vh] w-full max-w-2xl overflow-y-auto rounded-[22px] p-6 text-ink">
        <div className="flex items-start justify-between gap-3">
          <div>
            <div className="text-[11px] font-bold uppercase tracking-widest text-primary">PeoplePulse · Workspace</div>
            <h2 id="dialog-title" className="mt-1 text-xl font-extrabold">{title}</h2>
            {description && <p className="mt-1 text-sm text-muted">{description}</p>}
          </div>
          <button aria-label="Close" onClick={onClose} className="rounded-lg p-2 text-lg">✕</button>
        </div>
        <div className="mt-5 text-[15px]">{children}</div>
        <div className="mt-5 flex justify-end gap-2 border-t border-white/40 pt-4">
          <Button kind="secondary" onClick={onClose}>Cancel</Button>
          {onConfirm && <Button onClick={onConfirm}>{confirmLabel}</Button>}
        </div>
      </div>
    </div>
  );
}

export function Empty({ title, body }: { title: string; body: string }) {
  return (
    <div className="rounded-2xl border border-dashed border-line bg-white p-10 text-center dark:border-[#344052] dark:bg-[#1B2432]">
      <b className="text-base">{title}</b>
      <p className="mt-2 text-sm text-muted">{body}</p>
    </div>
  );
}

export function ErrorNote({ message }: { message: string }) {
  return <div className="rounded-xl bg-red-50 px-3 py-2 text-sm text-red-800 dark:bg-red-950/60 dark:text-red-200">{message}</div>;
}

export function Badge({ children, tone = "blue" }: { children: ReactNode; tone?: "blue" | "green" | "amber" | "red" }) {
  const colors = {
    blue: "bg-[#EEF1FF] text-[#4038B8]",
    green: "bg-emerald-100 text-emerald-800",
    amber: "bg-amber-100 text-amber-900",
    red: "bg-red-100 text-red-800",
  };
  return <span className={`inline-flex rounded-full px-2.5 py-0.5 text-xs font-bold ${colors[tone]}`}>{children}</span>;
}

export function Kpi({ label, value, hint }: { label: string; value: string | number; hint?: string }) {
  return (
    <div className="rounded-2xl border border-line bg-white p-4 shadow-card dark:border-[#344052] dark:bg-[#1B2432]">
      <div className="text-xs font-semibold uppercase tracking-wide text-muted">{label}</div>
      <div className="mt-3 text-2xl font-extrabold">{value}</div>
      {hint && <div className="mt-1 text-sm text-emerald-700 dark:text-emerald-300">{hint}</div>}
    </div>
  );
}

export function PageHeader({ title, subtitle, actions }: { title: string; subtitle: string; actions?: ReactNode }) {
  return (
    <div className="mb-5 flex flex-wrap items-start justify-between gap-3">
      <div>
        <h1 className="text-[1.65rem] font-extrabold tracking-tight text-ink">{title}</h1>
        <p className="mt-1 max-w-3xl text-sm text-muted">{subtitle}</p>
      </div>
      {actions && <div className="flex flex-wrap gap-2">{actions}</div>}
    </div>
  );
}

export type Column = { key: string; label: string; render?: (row: Record<string, unknown>) => ReactNode };

export function DataTable({ rows, columns, emptyTitle = "Nothing here yet", emptyBody = "Records appear after they are saved through the API." }: { rows: Record<string, unknown>[]; columns: Column[]; emptyTitle?: string; emptyBody?: string }) {
  if (!rows.length) return <Empty title={emptyTitle} body={emptyBody} />;
  return (
    <div className="overflow-auto rounded-2xl border border-line bg-white dark:border-[#344052] dark:bg-[#1B2432]">
      <table className="w-full text-left text-sm">
        <thead className="bg-canvas text-xs font-semibold uppercase tracking-wide text-[#526071] dark:bg-[#202B3A] dark:text-slate-300">
          <tr>{columns.map((column) => <th key={column.key} className="px-3 py-3">{column.label}</th>)}</tr>
        </thead>
        <tbody>
          {rows.map((row, index) => (
            <tr key={String(row.id || index)} className="border-t border-line dark:border-[#344052]">
              {columns.map((column) => <td key={column.key} className="px-3 py-3 align-top text-[15px]">{column.render ? column.render(row) : String(row[column.key] ?? "—")}</td>)}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function Skeleton() {
  return <div className="h-28 animate-pulse rounded-2xl bg-white dark:bg-[#1B2432]" />;
}

export function ChatLoadingBubble({ label = "Thinking" }: { label?: string }) {
  const [slow, setSlow] = useState(false);
  useEffect(() => {
    const timer = window.setTimeout(() => setSlow(true), 8000);
    return () => window.clearTimeout(timer);
  }, []);
  return (
    <div className="mr-8 rounded-2xl bg-[#F6F7FB] px-4 py-3 dark:bg-[#202B3A]" role="status" aria-live="polite">
      <div className="mb-1 text-[11px] font-bold uppercase tracking-wide text-muted">Agent</div>
      <div className="flex items-center gap-3">
        <span className="typing-dots" aria-hidden="true">
          <span />
          <span />
          <span />
        </span>
        <span className="text-sm text-muted">{slow ? "Still generating — the local model is working…" : `${label}…`}</span>
      </div>
    </div>
  );
}

export function Card({ children, className = "" }: { children: ReactNode; className?: string }) {
  return <div className={`rounded-2xl border border-line bg-white p-5 shadow-card dark:border-[#344052] dark:bg-[#1B2432] ${className}`}>{children}</div>;
}

export function BarList({ items, empty = "No data yet" }: { items: { label: string; value: number; hint?: string }[]; empty?: string }) {
  if (!items.length) return <p className="text-sm text-muted">{empty}</p>;
  const max = Math.max(...items.map((item) => item.value), 1);
  return (
    <div className="space-y-2.5">
      {items.map((item) => (
        <div key={item.label} className="grid grid-cols-[7.5rem_1fr_2.5rem] items-center gap-2 text-sm">
          <span className="truncate text-muted" title={item.hint || item.label}>{item.label}</span>
          <div className="h-2.5 overflow-hidden rounded-full bg-[#EEE9FF] dark:bg-[#242337]">
            <div className="h-2.5 rounded-full bg-gradient-to-r from-[#8B7CFF] to-[#5C4DFF]" style={{ width: `${Math.round((item.value / max) * 100)}%` }} />
          </div>
          <b className="text-right">{item.value}</b>
        </div>
      ))}
    </div>
  );
}

export function Tabs({ tabs, value, onChange }: { tabs: { id: string; label: string }[]; value: string; onChange: (id: string) => void }) {
  return (
    <div className="flex flex-wrap gap-1 border-b border-line dark:border-[#344052]" role="tablist">
      {tabs.map((tab) => (
        <button
          key={tab.id}
          type="button"
          role="tab"
          aria-selected={value === tab.id}
          className={`px-3 py-2 text-sm font-semibold ${value === tab.id ? "border-b-2 border-primary text-primary" : "text-muted"}`}
          onClick={() => onChange(tab.id)}
        >
          {tab.label}
        </button>
      ))}
    </div>
  );
}
