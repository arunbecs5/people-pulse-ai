import { Badge } from "./ui";

export function OverviewCard({ title, body }: { title: string; body: string }) {
  return (
    <div className="rounded-2xl border border-line bg-white p-4 dark:border-[#344052] dark:bg-[#1B2432]">
      <b className="text-sm">{title}</b>
      <p className="mt-2 text-xs text-muted">{body}</p>
      <div className="mt-4 flex flex-wrap gap-2"><Badge>Role-aware access</Badge><Badge>Audit tracked</Badge><Badge>API backed</Badge></div>
    </div>
  );
}
