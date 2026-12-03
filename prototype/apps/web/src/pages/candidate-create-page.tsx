import { FormEvent, useState } from "react";
import { Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { api, ApiError } from "../lib/api";
import { asRows, cell } from "../lib/demo";
import { Badge, Button, Card, ErrorNote, Field, PageHeader, inputClass } from "../components/ui";

type IntakeResult = {
  candidate?: Record<string, unknown>;
  parse?: Record<string, unknown> | null;
  fit?: Record<string, unknown> | null;
};

export function CandidateCreate() {
  const jobs = useQuery({ queryKey: ["/api/v1/jobs"], queryFn: () => api<unknown>("/api/v1/jobs") });
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<IntakeResult | null>(null);
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    setBusy(true);
    try {
      const form = new FormData(event.currentTarget);
      if (!String(form.get("job_id") || "")) form.delete("job_id");
      const file = form.get("file");
      if (!(file instanceof File) || !file.name) form.delete("file");
      const payload = await api<IntakeResult>("/api/v1/candidates/intake", { method: "POST", body: form });
      setResult(payload);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not create the candidate");
    } finally {
      setBusy(false);
    }
  }
  const fit = result?.fit as Record<string, unknown> | undefined;
  const detail = (fit?.detail || {}) as Record<string, unknown>;
  const skills = asRows(result?.parse?.skills);
  return (
    <section className="space-y-5">
      <PageHeader
        title="Add candidate"
        subtitle="Attach a resume to extract skills and score JD fit. Suggestions stay unconfirmed until you review them."
        actions={<Link to="/candidates" className="text-sm font-semibold text-primary">Back to pipeline</Link>}
      />
      {error ? <ErrorNote message={error} /> : null}
      <form className="grid gap-4 lg:grid-cols-2" onSubmit={submit}>
        <Card>
          <b>Candidate</b>
          <div className="mt-3 grid gap-3">
            <Field label="Full name"><input name="full_name" className={inputClass} required placeholder="Ananya Rao" /></Field>
            <Field label="Email"><input name="email" type="email" className={inputClass} /></Field>
            <Field label="Phone"><input name="phone" className={inputClass} /></Field>
            <Field label="Source"><input name="source" className={inputClass} defaultValue="manual" /></Field>
          </div>
        </Card>
        <Card>
          <b>Resume and job</b>
          <p className="mt-1 text-sm text-muted">PDF or DOCX is parsed immediately. The fit score is advisory.</p>
          <div className="mt-3 grid gap-3">
            <Field label="Target job">
              <select name="job_id" className={inputClass}>
                <option value="">Score later</option>
                {asRows(jobs.data).map((job) => <option key={String(job.id)} value={String(job.id)}>{cell(job.title)}</option>)}
              </select>
            </Field>
            <Field label="Resume"><input name="file" type="file" accept=".pdf,.docx,.txt,.md" className={inputClass} /></Field>
            <Button type="submit" disabled={busy}>{busy ? "Parsing…" : "Create and parse"}</Button>
          </div>
        </Card>
      </form>
      {result?.candidate ? (
        <Card>
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div>
              <b>{cell(result.candidate.full_name)}</b>
              <p className="text-sm text-muted">{cell(result.candidate.email)} · parse {cell(result.parse?.status || "not run")}</p>
            </div>
            <Link to={"/candidates/" + result.candidate.id}><Button kind="secondary">Open profile</Button></Link>
          </div>
          {result.parse?.error ? <div className="mt-3"><ErrorNote message={String(result.parse.error)} /></div> : null}
          {result.parse?.note ? <p className="mt-3 text-sm text-muted">{cell(result.parse.note)}</p> : null}
          {skills.length ? (
            <div className="mt-4 flex flex-wrap gap-2">
              {skills.map((skill) => (
                <Badge key={String(skill.original_name)} tone={skill.mapping_status === "matched" ? "green" : skill.mapping_status === "partial" ? "amber" : "blue"}>
                  {cell(skill.normalized_name || skill.original_name)}
                </Badge>
              ))}
            </div>
          ) : null}
          {fit ? (
            <div className="mt-5 rounded-2xl bg-canvas p-4 dark:bg-[#242337]">
              <div className="flex flex-wrap items-center gap-3">
                <div className="text-3xl font-extrabold text-primary">{cell(fit.overall)}%</div>
                <div>
                  <b>JD fit for {cell(fit.job_title)}</b>
                  <p className="text-sm text-muted">{cell(detail.explanation || fit.explanation)} Hiring decision: none.</p>
                </div>
              </div>
              <div className="mt-3 grid gap-2 text-sm md:grid-cols-3">
                <div>Matched<br /><b>{asRows(detail.matched_skills).map((item) => cell(item)).join(", ") || "—"}</b></div>
                <div>Partial<br /><b>{asRows(detail.partial_skills).map((item) => cell(item)).join(", ") || "—"}</b></div>
                <div>Missing<br /><b>{asRows(detail.missing_skills).map((item) => cell(item)).join(", ") || "—"}</b></div>
              </div>
            </div>
          ) : null}
        </Card>
      ) : null}
    </section>
  );
}
