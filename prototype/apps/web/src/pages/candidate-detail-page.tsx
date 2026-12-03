import { FormEvent, useMemo, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Check, Share2 } from "lucide-react";
import { api, ApiError } from "../lib/api";
import { asRows, cell } from "../lib/demo";
import { Badge, Button, Card, ErrorNote, Field, Tabs, inputClass } from "../components/ui";
import { Status } from "../components/status-badge";
import { QueryState } from "../components/query-state";
import { ViewResumeButton } from "../components/resume-viewer";
import { downloadAttachment } from "../lib/files";
import { Avatar, Breadcrumb, DonutScore, MeterBar, SkillOverlap } from "../components/charts";

type CandidateDetail = Record<string, unknown> & {
  applications?: Record<string, unknown>[];
  skills?: Record<string, unknown>[];
  extracted_skills?: Record<string, unknown>[];
  experience?: Record<string, unknown>[];
  education?: Record<string, unknown>[];
  notes?: Record<string, unknown>[];
  timeline?: Record<string, unknown>[];
  extraction?: Record<string, unknown> | null;
  resumes?: Record<string, unknown>[];
  similar?: Record<string, unknown>[];
};

function scoreLabel(value: number) {
  if (value >= 80) return "Excellent";
  if (value >= 60) return "Very good";
  if (value >= 40) return "Good";
  return "Weak";
}

export function CandidateDetail() {
  const { candidateId } = useParams();
  const client = useQueryClient();
  const [tab, setTab] = useState("match");
  const [error, setError] = useState("");
  const [fit, setFit] = useState<Record<string, unknown> | null>(null);
  const jobs = useQuery({ queryKey: ["/api/v1/jobs"], queryFn: () => api<unknown>("/api/v1/jobs") });
  const query = useQuery({
    queryKey: ["/api/v1/candidates", candidateId],
    enabled: Boolean(candidateId),
    queryFn: () => api<CandidateDetail>("/api/v1/candidates/" + candidateId),
  });
  const candidate = query.data;
  const applications = candidate?.applications || [];
  const selected = applications[0] || {};
  const storedFit = useMemo(() => {
    if (fit) return fit;
    if (selected.latest_score == null) return null;
    return {
      overall: selected.latest_score,
      criterion_scores: selected.criterion_scores,
      explanation: selected.explanation,
      evidence: selected.evidence,
      detail: {
        matched_skills: asRows((selected.evidence as Record<string, unknown> | undefined)?.matched),
        missing_skills: asRows((selected.evidence as Record<string, unknown> | undefined)?.missing),
        partial_skills: asRows((selected.evidence as Record<string, unknown> | undefined)?.partial),
      },
    };
  }, [fit, selected]);
  const criteria = (storedFit?.criterion_scores || storedFit?.detail) as Record<string, unknown> | undefined;
  const overall = Number(storedFit?.overall || 0);
  const matched = asRows((storedFit?.detail as Record<string, unknown> | undefined)?.matched_skills).map((item) => cell(item)).filter((item) => item !== "—");
  const missing = asRows((storedFit?.detail as Record<string, unknown> | undefined)?.missing_skills).map((item) => cell(item)).filter((item) => item !== "—");
  const evidence = storedFit?.evidence;
  const evidenceMatched = Array.isArray(evidence) ? [] : asRows((evidence as Record<string, unknown> | undefined)?.matched);
  const evidenceMissing = Array.isArray(evidence) ? [] : asRows((evidence as Record<string, unknown> | undefined)?.missing);
  const matchedNames = matched.length ? matched : evidenceMatched.map((item) => cell(item));
  const missingNames = missing.length ? missing : evidenceMissing.map((item) => cell(item));
  const jobSkills = asRows(selected.job_skills);
  async function refresh() {
    await client.invalidateQueries({ queryKey: ["/api/v1/candidates", candidateId] });
    await client.invalidateQueries({ queryKey: ["/api/v1/applications"] });
  }
  async function act(path: string, init: RequestInit) {
    setError("");
    try {
      await api(path, init);
      await refresh();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "The request failed");
    }
  }
  async function confirmSkill(skillId: unknown, action: string) {
    const profileId = candidate?.extraction?.id;
    if (!profileId) return;
    await act("/api/v1/candidates/" + candidateId + "/extractions/" + profileId + "/confirm", {
      method: "POST",
      body: JSON.stringify({ skills: [{ extracted_skill_id: skillId, action }] }),
    });
  }
  async function associate(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    await act("/api/v1/candidates/" + candidateId + "/applications", { method: "POST", body: JSON.stringify({ job_id: data.get("job_id") }) });
  }
  async function uploadResume(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    await act("/api/v1/candidates/" + candidateId + "/resumes", { method: "POST", body: new FormData(event.currentTarget) });
  }
  async function scoreFit(jobId?: unknown) {
    setError("");
    try {
      const scored = await api<Record<string, unknown>>("/api/v1/candidates/" + candidateId + "/fit" + (jobId ? `?job_id=${jobId}` : ""), { method: "POST" });
      setFit(scored);
      await refresh();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not score JD fit");
    }
  }
  async function addNote(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    await act("/api/v1/candidates/" + candidateId + "/notes", { method: "POST", body: JSON.stringify({ body: data.get("body") }) });
    event.currentTarget.reset();
  }
  const why = [
    matchedNames.length ? `Strong overlap in ${matchedNames.slice(0, 4).join(", ")}` : "Confirm extracted skills to improve the overlap explanation.",
    Number(candidate?.total_experience || 0) ? `Experience building for about ${cell(candidate?.total_experience)} years` : "Experience is not yet on the profile.",
    missingNames.length ? `Gaps to probe: ${missingNames.slice(0, 3).join(", ")}` : "No missing required skills on the latest score.",
  ];
  return (
    <section className="space-y-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <Breadcrumb items={[{ label: "Talent pool", to: "/candidates" }, { label: cell(candidate?.full_name || "Candidate") }, { label: "Match details" }]} />
          <h1 className="text-[1.65rem] font-extrabold tracking-tight">Semantic JD matching</h1>
          <p className="mt-1 text-sm text-muted">
            Job: {cell(selected.title || "Not associated")} · Location: {cell(selected.location_text || "—")} · Posted {cell(selected.job_posted_at)}
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Link to="/candidates"><Button kind="secondary">Back to candidate</Button></Link>
          <Button kind="secondary"><Share2 className="h-4 w-4" /> Share match</Button>
        </div>
      </div>
      {error ? <ErrorNote message={error} /> : null}
      <QueryState query={query}>
        {candidate ? (
          <>
            <div className="grid gap-4 xl:grid-cols-[280px_1fr_280px]">
              <Card>
                <div className="flex items-start gap-3">
                  <Avatar name={candidate.full_name} />
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <b>{cell(candidate.full_name)}</b>
                      {candidate.extraction ? <Badge>AI parsed</Badge> : null}
                    </div>
                    <p className="text-sm text-muted">
                      {cell(candidate.summary) !== "—"
                        ? cell(candidate.summary)
                        : candidate.total_experience
                          ? `${cell(candidate.total_experience)} yrs`
                          : "Experience not on file"}
                    </p>
                    {cell(candidate.source) !== "—" ? <p className="text-xs capitalize text-muted">Source {cell(candidate.source)}</p> : null}
                  </div>
                </div>
                <div className="mt-4 space-y-1 text-sm text-muted">
                  <div>{cell(candidate.email)}</div>
                  <div>{cell(candidate.phone)}</div>
                  <div>Status <Status value={candidate.status} /></div>
                </div>
                <Link to="#resume" onClick={() => setTab("resume")} className="mt-4 inline-block text-sm font-semibold text-primary">View full profile →</Link>
              </Card>
              <Card>
                <div className="flex flex-wrap items-start justify-between gap-4">
                  <div>
                    <b>Overall match score</b>
                    <p className="text-xs text-muted">Advisory only · not a hiring decision</p>
                  </div>
                  {overall >= 80 ? <Badge tone="green">Strong semantic match</Badge> : overall ? <Badge tone="amber">Needs recruiter review</Badge> : <Badge>Not scored</Badge>}
                </div>
                <div className="mt-4 flex flex-wrap items-center gap-8">
                  <DonutScore value={overall} />
                  <div className="min-w-[220px] flex-1 space-y-3">
                    <MeterBar label="Skills" hint="Technical and tool-based capabilities" value={Number(criteria?.required_skills || 0)} />
                    <MeterBar label="Experience" hint="Years and depth of relevant experience" value={Number(criteria?.relevant_experience || 0)} />
                    <MeterBar label="Domain" hint="Industry and problem-domain alignment" value={Number(criteria?.domain_experience || criteria?.jd_alignment || 0)} />
                  </div>
                </div>
                <div className="soft-banner mt-5 rounded-xl px-4 py-3 text-sm text-[#4038B8]">
                  This match is based on job requirements and candidate evidence. We compare skills, experience, and JD alignment — it is not a hiring decision.
                </div>
              </Card>
              <div className="space-y-4">
                <Card>
                  <b>Why this candidate matches</b>
                  <ul className="mt-3 space-y-2 text-sm">
                    {why.map((line) => (
                      <li key={line} className="flex gap-2 text-ink">
                        <Check className="mt-0.5 h-4 w-4 shrink-0 text-emerald-500" />
                        <span>{line}</span>
                      </li>
                    ))}
                  </ul>
                </Card>
                <Card>
                  <div className="mb-3 flex items-center justify-between text-sm">
                    <b>Skills overlap</b>
                    <span className="text-xs text-muted">Matched · Missing</span>
                  </div>
                  <div className="space-y-2">
                    {jobSkills.length ? jobSkills.map((skill) => {
                      const name = cell(skill.skill_name);
                      const hit = matchedNames.some((item) => item.toLowerCase() === name.toLowerCase());
                      return <SkillOverlap key={name} name={name} matched={hit} value={hit ? 100 : 40} />;
                    }) : (matchedNames.length || missingNames.length) ? (
                      <>
                        {matchedNames.map((name) => <SkillOverlap key={name} name={name} matched value={100} />)}
                        {missingNames.map((name) => <SkillOverlap key={name} name={name} matched={false} value={35} />)}
                      </>
                    ) : <p className="text-sm text-muted">Score a job to see overlap.</p>}
                  </div>
                </Card>
              </div>
            </div>
            <div className="grid gap-4 lg:grid-cols-[280px_1fr]">
              <Card>
                <b>Job description</b>
                <h2 className="mt-2 text-lg font-bold">{cell(selected.title || "No job associated")}</h2>
                <p className="mt-2 text-sm text-muted">{cell(selected.responsibilities) !== "—" ? cell(selected.responsibilities) : "Associate this candidate with a requisition to load the JD."}</p>
                {jobSkills.length ? (
                  <ul className="mt-3 list-disc space-y-1 pl-4 text-sm">
                    {jobSkills.map((skill) => <li key={cell(skill.skill_name)}>{cell(skill.skill_name)} · {cell(skill.requirement)}</li>)}
                  </ul>
                ) : null}
                {selected.job_id ? <Link className="mt-3 inline-block text-sm font-semibold text-primary" to={"/jobs/" + selected.job_id}>View full JD →</Link> : null}
              </Card>
              <Card>
                <b>Detailed score breakdown</b>
                <div className="mt-4 overflow-auto">
                  <table className="w-full text-left text-sm">
                    <thead className="text-xs uppercase tracking-wide text-muted">
                      <tr><th className="pb-2">Category</th><th className="pb-2">What we look for</th><th className="pb-2">Candidate strength</th><th className="pb-2">Score</th></tr>
                    </thead>
                    <tbody className="divide-y divide-line">
                      {[
                        { name: "Skills", hint: "Programming languages, frameworks, tools", value: Number(criteria?.required_skills || 0), chips: matchedNames },
                        { name: "Experience", hint: "Years of experience and relevance", value: Number(criteria?.relevant_experience || 0), chips: [cell(candidate.total_experience) + " yrs"] },
                        { name: "Domain", hint: "Industry knowledge and use cases", value: Number(criteria?.domain_experience || 0), chips: [] },
                        { name: "Education", hint: "Educational background relevance", value: Number(criteria?.certifications_education || 0), chips: (candidate.education || []).map((row) => cell(row.degree || row.school)) },
                      ].map((row) => (
                        <tr key={row.name}>
                          <td className="py-3 font-semibold">{row.name}</td>
                          <td className="py-3 text-muted">{row.hint}</td>
                          <td className="py-3">{row.chips.filter(Boolean).slice(0, 3).join(" · ") || "—"}</td>
                          <td className="py-3"><b className="text-primary">{row.value ? `${Math.round(row.value)}%` : "—"}</b><div className="text-xs text-muted">{row.value ? scoreLabel(row.value) : ""}</div></td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
                {(candidate.similar || []).length ? (
                  <div className="mt-5">
                    <b className="text-sm">Similar candidates</b>
                    <div className="mt-2 space-y-2">
                      {(candidate.similar || []).map((row) => (
                        <Link key={String(row.id)} to={"/candidates/" + row.id} className="flex items-center justify-between rounded-xl bg-canvas px-3 py-2 text-sm">
                          <span className="flex items-center gap-2"><Avatar name={row.full_name} /><span>{cell(row.full_name)}</span></span>
                          <b className="text-primary">{row.overall == null ? "—" : `${Math.round(Number(row.overall))}%`}</b>
                        </Link>
                      ))}
                    </div>
                  </div>
                ) : null}
              </Card>
            </div>
            <div className="soft-banner flex flex-wrap items-center justify-between gap-3 rounded-2xl px-5 py-4">
              <div>
                <b className="text-[#4038B8]">AI recommendation</b>
                <p className="text-sm text-[#4038B8]">{overall >= 80 ? `${cell(candidate.full_name)} is a strong fit for this role. Shortlist stays a recruiter action.` : "Score the profile against a job, then a recruiter or hiring manager decides."}</p>
              </div>
              <div className="flex flex-wrap gap-2">
                {selected.id ? <Button onClick={() => act("/api/v1/applications/" + selected.id + "/stage", { method: "POST", body: JSON.stringify({ stage: "shortlisted" }) })}>Add to shortlist</Button> : null}
                {selected.id ? <Button kind="secondary" onClick={() => act("/api/v1/applications/" + selected.id + "/stage", { method: "POST", body: JSON.stringify({ stage: "screening" }) })}>Move to review</Button> : null}
                {selected.id ? <Button kind="danger" onClick={() => act("/api/v1/applications/" + selected.id + "/stage", { method: "POST", body: JSON.stringify({ stage: "rejected" }) })}>Not a fit</Button> : null}
              </div>
            </div>
            <Tabs
              value={tab}
              onChange={setTab}
              tabs={[
                { id: "match", label: "Match" },
                { id: "resume", label: "Resume review" },
                { id: "fit", label: "Score another job" },
                { id: "applications", label: "Applications" },
                { id: "timeline", label: "Timeline" },
              ]}
            />
            {tab === "match" ? (
              <Card>
                <p className="text-sm text-muted">The match view above uses the latest scored application. Use Resume review to confirm extracted skills, then score again if needed.</p>
              </Card>
            ) : null}
            {tab === "resume" ? (
              <div id="resume" className="space-y-3">
                <form className="flex flex-wrap gap-3" onSubmit={uploadResume}>
                  <input name="file" type="file" accept=".pdf,.docx,.txt,.md" className={inputClass} required />
                  <Button type="submit">Attach resume</Button>
                </form>
                {(candidate.resumes || []).map((doc) => (
                  <Card key={String(doc.id)}>
                    <div className="flex flex-wrap items-center justify-between gap-3">
                      <div>
                        <b>{cell(doc.file_name)}</b>
                        <p className="text-sm text-muted">v{cell(doc.version_no)} · {doc.is_current ? "current" : "previous"} · <Status value={doc.scan_status} /></p>
                      </div>
                      <div className="flex gap-2">
                        <ViewResumeButton
                          path={"/api/v1/candidates/" + candidateId + "/resumes/" + doc.id + "/content"}
                          fileName={String(doc.file_name || "resume")}
                          fallbackText={String(candidate.extraction?.raw_preview || "")}
                        />
                        <Button kind="secondary" onClick={() => downloadAttachment("/api/v1/candidates/" + candidateId + "/resumes/" + doc.id + "/content", String(doc.file_name || "resume"))}>Download</Button>
                      </div>
                    </div>
                  </Card>
                ))}
                {(candidate.extracted_skills || []).map((skill) => (
                  <Card key={String(skill.id)}>
                    <div className="flex flex-wrap items-start justify-between gap-3">
                      <div>
                        <b>{cell(skill.original_name)}</b>
                        <div className="text-sm text-muted">{cell(skill.normalized_name)} · {cell(skill.mapping_status)} · {cell(skill.confidence)}</div>
                        <p className="mt-1 text-sm">{cell(skill.evidence)}</p>
                        <Status value={skill.review_status} />
                      </div>
                      {skill.review_status === "pending" ? (
                        <div className="flex gap-2">
                          <Button kind="secondary" onClick={() => confirmSkill(skill.id, "confirm")}>Accept</Button>
                          <Button kind="danger" onClick={() => confirmSkill(skill.id, "reject")}>Reject</Button>
                        </div>
                      ) : null}
                    </div>
                  </Card>
                ))}
              </div>
            ) : null}
            {tab === "fit" ? (
              <form className="flex flex-wrap gap-3" onSubmit={async (event) => { event.preventDefault(); const data = new FormData(event.currentTarget); await scoreFit(data.get("job_id")); }}>
                <Field label="Job">
                  <select name="job_id" className={inputClass}>
                    {asRows(jobs.data).map((job) => <option key={String(job.id)} value={String(job.id)}>{cell(job.title)}</option>)}
                  </select>
                </Field>
                <div className="flex items-end"><Button type="submit">Score JD fit</Button></div>
              </form>
            ) : null}
            {tab === "applications" ? (
              <div className="space-y-4">
                <form className="flex flex-wrap gap-3" onSubmit={associate}>
                  <Field label="Associate with job">
                    <select name="job_id" className={inputClass} required>
                      {asRows(jobs.data).map((job) => <option key={String(job.id)} value={String(job.id)}>{cell(job.title)}</option>)}
                    </select>
                  </Field>
                  <div className="flex items-end"><Button type="submit">Associate</Button></div>
                </form>
                <div className="grid gap-3 md:grid-cols-2">
                  {applications.map((row) => (
                    <Card key={String(row.id)}>
                      <Link className="font-semibold text-primary" to={"/jobs/" + row.job_id}>{cell(row.title)}</Link>
                      <div className="mt-2 flex gap-2"><Status value={row.stage} /><Status value={row.status} /></div>
                      <p className="mt-2 text-sm">Fit {row.latest_score == null ? "—" : `${cell(row.latest_score)}%`}</p>
                    </Card>
                  ))}
                </div>
              </div>
            ) : null}
            {tab === "timeline" ? (
              <div className="space-y-4">
                <form className="flex gap-3" onSubmit={addNote}>
                  <input name="body" className={inputClass} placeholder="Recruiter note" required />
                  <Button type="submit">Add note</Button>
                </form>
                {(candidate.notes || []).map((row) => <Card key={String(row.id)}><p>{cell(row.body)}</p><p className="text-xs text-muted">{cell(row.created_at)}</p></Card>)}
                {(candidate.timeline || []).map((row) => <Card key={String(row.id)}><b className="text-sm">{cell(row.event_type)}</b><p className="text-sm text-muted">{cell(row.message)} · {cell(row.created_at)}</p></Card>)}
              </div>
            ) : null}
          </>
        ) : null}
      </QueryState>
    </section>
  );
}
