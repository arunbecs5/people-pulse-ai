import { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "../lib/api";
import { asRows, cell } from "../lib/demo";
import { Button, Card, DataTable, PageHeader, inputClass } from "../components/ui";
import { ViewResumeButton } from "../components/resume-viewer";
import { downloadAttachment } from "../lib/files";
import { useRows } from "../hooks/use-rows";
import { Status } from "../components/status-badge";
import { QueryState } from "../components/query-state";

export function Profile() {
  const client = useQueryClient();
  const profile = useQuery({ queryKey: ["me"], queryFn: () => api<Record<string, unknown>>("/api/v1/employees/me") });
  const resumes = useRows("/api/v1/employees/me/resumes");
  const [job, setJob] = useState<Record<string, unknown> | null>(null);
  const data = profile.data;
  return (
    <section>
      <PageHeader title="Employee Workspace" subtitle="Self-service profile, resume parsing, and skill confirmation. Suggestions do not overwrite manager-validated proficiency." />
      <QueryState query={profile}>
        {data && (
          <div className="mb-5 grid gap-4 lg:grid-cols-3">
            <div className="rounded-2xl border border-line bg-white p-5 lg:col-span-2 dark:border-[#344052] dark:bg-[#1B2432]">
              <div className="text-lg font-extrabold">{cell(data.first_name)} {cell(data.last_name)}</div>
              <p className="text-xs text-muted">{cell(data.designation)} · {cell(data.department)}</p>
              <div className="mt-4 grid gap-3 md:grid-cols-2 text-xs">
                <div>Employee ID<br /><b>{cell(data.employee_code)}</b></div>
                <div>Work email<br /><b>{cell(data.work_email)}</b></div>
                <div>Manager<br /><b>{cell(data.manager_name)}</b></div>
                <div>Location<br /><b>{cell(data.location)}</b></div>
                <div>Status<br /><Status value={data.status} /></div>
                <div>Employment<br /><b>{cell(data.employment_type)}</b></div>
              </div>
              <p className="mt-4 text-xs text-muted">{cell(data.bio)}</p>
            </div>
            <div className="rounded-2xl border border-line bg-white p-5 dark:border-[#344052] dark:bg-[#1B2432]">
              <b className="text-sm">Skills</b>
              <div className="mt-3 space-y-2">
                {asRows(data.skills).map((skill) => (
                  <div key={String(skill.id)} className="flex items-center justify-between text-xs">
                    <span>{cell(skill.name)}</span>
                    <Status value={skill.validation_status} />
                  </div>
                ))}
              </div>
            </div>
          </div>
        )}
      </QueryState>
      <form className="mb-4 flex flex-wrap items-center gap-3" onSubmit={async (event) => {
        event.preventDefault();
        const queued = await api<{ job_id: string }>("/api/v1/employees/me/resume", { method: "POST", body: new FormData(event.currentTarget) });
        setJob(await api<Record<string, unknown>>("/api/v1/resume-jobs/" + queued.job_id));
        await client.invalidateQueries({ queryKey: ["/api/v1/employees/me/resumes"] });
      }}>
        <input name="file" type="file" className={inputClass} />
        <Button type="submit">Upload resume</Button>
      </form>
      <QueryState query={resumes}><DataTable rows={resumes.data || []} columns={[
        { key: "file_name", label: "Resume", render: (row) => cell(row.file_name || row.storage_key) },
        { key: "created_at", label: "Uploaded", render: (row) => cell(row.created_at) },
        { key: "scan_status", label: "Scan", render: (row) => cell(row.scan_status) },
        { key: "id", label: "File", render: (row) => (
          <div className="flex flex-wrap gap-2">
            <ViewResumeButton path={"/api/v1/employees/me/resumes/" + row.id + "/content"} fileName={String(row.file_name || "resume")} />
            <Button kind="secondary" onClick={() => downloadAttachment("/api/v1/employees/me/resumes/" + row.id + "/content", String(row.file_name || "resume"))}>Download</Button>
          </div>
        ) },
      ]} emptyTitle="No resume uploaded" emptyBody="PDF and DOCX files are stored and parsed asynchronously." /></QueryState>
      {job && (
        <Card className="mt-4">
          <b>Parse status</b>
          <p className="mt-1 text-sm text-muted">{cell((job.job as Record<string, unknown> | undefined)?.status || job.status)} · {cell((job.job as Record<string, unknown> | undefined)?.last_error)}</p>
          <div className="mt-3 space-y-2">
            {asRows(job.skills).map((skill) => (
              <div key={String(skill.id)} className="flex flex-wrap items-center justify-between gap-2 rounded-xl bg-canvas p-3 text-sm dark:bg-[#242337]">
                <div>
                  <b>{cell(skill.original_name)}</b>
                  <div className="text-muted">{cell(skill.normalized_name)} · {cell(skill.mapping_status)} · {cell(skill.confidence)}</div>
                  <div className="text-muted">{cell(skill.evidence)}</div>
                </div>
                <div className="flex gap-2">
                  <Button kind="secondary" onClick={() => api("/api/v1/employees/me/resume-reviews", { method: "POST", body: JSON.stringify({ items: [{ extracted_skill_id: skill.id, action: "confirm" }] }) })}>Confirm</Button>
                  <Button kind="danger" onClick={() => api("/api/v1/employees/me/resume-reviews", { method: "POST", body: JSON.stringify({ items: [{ extracted_skill_id: skill.id, action: "reject" }] }) })}>Reject</Button>
                </div>
              </div>
            ))}
          </div>
        </Card>
      )}
    </section>
  );
}
