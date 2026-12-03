import { FormEvent, useMemo, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useMutation } from "@tanstack/react-query";
import { Eye, Pencil, Sparkles } from "lucide-react";
import { api, ApiError } from "../lib/api";
import { Badge, Button, Card, ErrorNote, Field, inputClass } from "../components/ui";
import { Breadcrumb } from "../components/charts";

type ChatItem = { role: "user" | "agent"; text: string };

type Brief = {
  title: string;
  department: string;
  location: string;
  employment_type: string;
  experience: string;
  required_skills: string;
  preferred_skills: string;
  context: string;
};

type JdDraft = {
  content_md?: string | null;
  brief?: Partial<Brief> | null;
  source?: string;
  provider?: string;
  published?: boolean;
  missing?: string[];
};

const STARTERS = [
  "Need a Senior Backend Engineer in Bengaluru, hybrid, 6+ years, Python FastAPI PostgreSQL Kafka.",
  "Draft a UI/UX Designer internship in Hyderabad, onsite, Figma and user research.",
  "Contract Data Engineer, remote, Spark AWS and SQL, 4-7 years.",
];

const EMPTY_BRIEF: Brief = {
  title: "",
  department: "",
  location: "",
  employment_type: "full_time",
  experience: "",
  required_skills: "",
  preferred_skills: "",
  context: "",
};

function mergeBrief(previous: Brief, incoming?: Partial<Brief> | null): Brief {
  if (!incoming) return previous;
  return {
    title: String(incoming.title || previous.title || "").trim(),
    department: String(incoming.department || previous.department || "").trim(),
    location: String(incoming.location || previous.location || "").trim(),
    employment_type: String(incoming.employment_type || previous.employment_type || "full_time"),
    experience: String(incoming.experience || previous.experience || "").trim(),
    required_skills: String(incoming.required_skills || previous.required_skills || "").trim(),
    preferred_skills: String(incoming.preferred_skills || previous.preferred_skills || "").trim(),
    context: String(incoming.context || previous.context || "").trim(),
  };
}

function coachReply(brief: Brief, agentText: string, hasDraft: boolean) {
  const weak = /no registered tools|did not return a reply|the agent request failed/i.test(agentText);
  if (!weak && agentText.trim()) return agentText;
  if (hasDraft && brief.title) {
    return `Draft preview is ready for ${brief.title}. Review it on the right, switch to Edit if you want to change wording, then save it as a requisition. I will not publish from chat.`;
  }
  const missing = [];
  if (!brief.title) missing.push("the job title");
  if (!brief.location) missing.push("location");
  if (!brief.required_skills) missing.push("must-have skills");
  if (!brief.experience) missing.push("years of experience");
  if (missing.length) {
    return `I captured what I could from the conversation. I still need ${missing.join(", ")} before drafting. I will not publish the requisition.`;
  }
  return `I have ${brief.title}. The preview is on the right. It stays a draft until HR approves it.`;
}

function renderInline(text: string) {
  return text.split(/(\*\*[^*]+\*\*)/g).map((part, index) => {
    if (part.startsWith("**") && part.endsWith("**")) {
      return <strong key={index}>{part.slice(2, -2)}</strong>;
    }
    return <span key={index}>{part}</span>;
  });
}

function MarkdownPreview({ markdown }: { markdown: string }) {
  const lines = markdown.split("\n");
  return (
    <div className="space-y-2 text-[14.5px] leading-6 text-ink">
      {lines.map((line, index) => {
        if (line.startsWith("# ")) {
          return <h2 key={index} className="text-[1.35rem] font-extrabold tracking-tight">{line.slice(2)}</h2>;
        }
        if (line.startsWith("## ")) {
          return <h3 key={index} className="pt-3 text-[11px] font-bold uppercase tracking-[0.14em] text-[#5C4DFF]">{line.slice(3)}</h3>;
        }
        if (line.startsWith("- ")) {
          return (
            <div key={index} className="flex gap-2 pl-1">
              <span className="mt-2 h-1.5 w-1.5 shrink-0 rounded-full bg-[#6D5EF6]" />
              <span>{renderInline(line.slice(2))}</span>
            </div>
          );
        }
        if (!line.trim()) return <div key={index} className="h-1" />;
        return <p key={index}>{renderInline(line)}</p>;
      })}
    </div>
  );
}

async function requestPreview(payload: Record<string, unknown>) {
  return api<JdDraft>("/api/v1/jobs/descriptions/preview", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function JobCreate() {
  const navigate = useNavigate();
  const [prompt, setPrompt] = useState("");
  const [history, setHistory] = useState<ChatItem[]>([{
    role: "agent",
    text: "Tell me the role, location, experience, and must-have skills. I will draft a job description and show a preview on the right. I will not publish the requisition.",
  }]);
  const [brief, setBrief] = useState<Brief>(EMPTY_BRIEF);
  const [draft, setDraft] = useState("");
  const [jobId, setJobId] = useState("");
  const [source, setSource] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [mode, setMode] = useState<"preview" | "edit">("preview");
  const userMessages = useMemo(() => history.filter((item) => item.role === "user").map((item) => item.text), [history]);

  function applyDraft(payload: JdDraft | undefined, previous: Brief) {
    const next = mergeBrief(previous, payload?.brief);
    if (payload?.content_md) {
      setDraft(payload.content_md);
      setSource([payload.source, payload.provider].filter(Boolean).join(" · "));
      setMode("preview");
    }
    setBrief(next);
    return { next, hasDraft: Boolean(payload?.content_md) };
  }

  const chat = useMutation({
    mutationFn: async (message: string) => {
      const conversation = [...userMessages, message].join("\n");
      try {
        const data = await api<Record<string, unknown>>("/api/v1/agents/execute", {
          method: "POST",
          body: JSON.stringify({
            agent_code: "jd_generation",
            message: `Help draft a job description from this conversation. Ask only for missing facts. Do not publish.\n\n${conversation}`,
          }),
        });
        const embedded = data.jd_draft && typeof data.jd_draft === "object" ? data.jd_draft as JdDraft : null;
        if (embedded?.content_md) {
          return { reply: typeof data.reply === "string" ? data.reply : typeof data.text === "string" ? data.text : "", draft: embedded };
        }
        const preview = await requestPreview({ context: conversation, current_content_md: draft || undefined });
        const reply = typeof data.reply === "string" ? data.reply : typeof data.text === "string" ? data.text : "";
        return { reply, draft: preview };
      } catch (err) {
        const preview = await requestPreview({ context: conversation, current_content_md: draft || undefined });
        if (preview.content_md) {
          return { reply: "", draft: preview, fallback: true };
        }
        throw err;
      }
    },
    onSuccess: (data, message) => {
      const applied = applyDraft(data.draft, brief);
      setHistory((current) => [...current, { role: "user", text: message }, { role: "agent", text: coachReply(applied.next, data.reply, applied.hasDraft) }]);
    },
    onError: (err, message) => {
      setHistory((current) => [...current, { role: "user", text: message }, { role: "agent", text: coachReply(brief, err instanceof ApiError ? err.message : "", false) }]);
      setError(err instanceof ApiError ? err.message : "The JD agent could not draft from that prompt");
    },
  });

  async function send(message: string) {
    const text = message.trim();
    if (!text || chat.isPending) return;
    setPrompt("");
    setError("");
    chat.mutate(text);
  }

  async function refreshPreview() {
    if (busy) return;
    setError("");
    setBusy(true);
    try {
      const preview = await requestPreview({
        title: brief.title || undefined,
        department: brief.department || undefined,
        experience: brief.experience || undefined,
        employment_type: brief.employment_type || undefined,
        location: brief.location || undefined,
        required_skills: brief.required_skills || undefined,
        preferred_skills: brief.preferred_skills || undefined,
        context: brief.context || userMessages.join("\n"),
        current_content_md: draft || undefined,
      });
      const applied = applyDraft(preview, brief);
      if (!applied.hasDraft) {
        setError("Add a job title so I can refresh the preview.");
      }
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not refresh the preview");
    } finally {
      setBusy(false);
    }
  }

  async function ensureJob() {
    if (jobId) return jobId;
    const title = brief.title || "Untitled role";
    const experienceMin = Number(String(brief.experience).match(/\d+/)?.[0] || "3");
    const created = await api<{ id: string }>("/api/v1/jobs", {
      method: "POST",
      body: JSON.stringify({
        title,
        employment_type: brief.employment_type || "full_time",
        location_text: brief.location || undefined,
        experience_min: experienceMin,
        required_skills: brief.required_skills.split(",").map((item) => item.trim()).filter(Boolean),
        preferred_skills: brief.preferred_skills.split(",").map((item) => item.trim()).filter(Boolean),
        responsibilities: brief.context,
      }),
    });
    setJobId(created.id);
    return created.id;
  }

  async function saveDraft() {
    if (!draft) return;
    setError("");
    setBusy(true);
    try {
      const id = await ensureJob();
      await api("/api/v1/jobs/" + id + "/descriptions", { method: "PUT", body: JSON.stringify({ content_md: draft }) });
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not save the draft");
    } finally {
      setBusy(false);
    }
  }

  async function submitForApproval() {
    if (!draft) return;
    setError("");
    setBusy(true);
    try {
      const id = await ensureJob();
      await api("/api/v1/jobs/" + id + "/descriptions", { method: "PUT", body: JSON.stringify({ content_md: draft }) });
      await api("/api/v1/jobs/" + id + "/submit", { method: "POST" });
      navigate("/jobs/" + id);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not submit for approval");
    } finally {
      setBusy(false);
    }
  }

  function onSubmit(event: FormEvent) {
    event.preventDefault();
    void send(prompt);
  }

  return (
    <section className="space-y-5">
      <Breadcrumb items={[{ label: "Jobs", to: "/jobs" }, { label: "Add job description" }]} />
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h1 className="text-[1.65rem] font-extrabold tracking-tight">Add job description</h1>
          <p className="mt-1 max-w-2xl text-sm text-muted">Describe the role in conversation. The JD Generation Agent drafts a preview on the right. Publishing still needs HR approval.</p>
        </div>
        <Link to="/jobs"><Button kind="secondary">Back to listings</Button></Link>
      </div>
      {error ? <ErrorNote message={error} /> : null}
      <div className="grid gap-4 xl:grid-cols-[1.05fr_0.95fr]">
        <Card className="flex min-h-[32rem] flex-col">
          <div className="mb-4 flex items-center gap-2">
            <span className="grid h-9 w-9 place-items-center rounded-xl bg-[#6D5EF6] text-white"><Sparkles className="h-4 w-4" /></span>
            <div>
              <b>JD Generation Agent</b>
              <p className="text-xs text-muted">Conversational draft · not a published job</p>
            </div>
          </div>
          <div className="min-h-0 flex-1 space-y-3 overflow-y-auto pr-1">
            {history.map((item, index) => (
              <div key={index} className={`rounded-2xl px-4 py-3 text-[15px] leading-6 ${item.role === "user" ? "ml-8 bg-soft" : "mr-8 bg-[#F6F7FB] dark:bg-[#202B3A]"}`}>
                <div className="mb-1 text-[11px] font-bold uppercase tracking-wide text-muted">{item.role === "user" ? "You" : "Agent"}</div>
                <p className="whitespace-pre-wrap">{item.text}</p>
              </div>
            ))}
            {chat.isPending ? <p className="text-sm text-muted">Drafting a preview…</p> : null}
          </div>
          <div className="mt-4 flex flex-wrap gap-2">
            {STARTERS.map((item) => (
              <button key={item} type="button" className="rounded-full border border-line bg-white px-3 py-1.5 text-left text-xs font-semibold text-[#4B43C8] hover:bg-soft" onClick={() => void send(item)}>
                {item}
              </button>
            ))}
          </div>
          <form className="mt-3 flex gap-2" onSubmit={onSubmit}>
            <input className={inputClass} value={prompt} onChange={(event) => setPrompt(event.target.value)} placeholder="Describe the role, location, and skills…" />
            <Button type="submit" disabled={chat.isPending || !prompt.trim()}>{chat.isPending ? "Sending…" : "Send"}</Button>
          </form>
        </Card>
        <div className="space-y-4">
          <Card className="min-h-[22rem]">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <b>Job description</b>
                <p className="text-xs text-muted">Preview the draft, or switch to Edit to change wording.</p>
              </div>
              <div className="flex items-center gap-2">
                {source ? <Badge>{source}</Badge> : null}
                <div className="inline-flex rounded-xl border border-line bg-soft p-1">
                  <button type="button" className={`inline-flex items-center gap-1 rounded-lg px-3 py-1.5 text-xs font-bold ${mode === "preview" ? "bg-white text-[#4B43C8] shadow-sm" : "text-muted"}`} onClick={() => setMode("preview")}>
                    <Eye className="h-3.5 w-3.5" /> Preview
                  </button>
                  <button type="button" className={`inline-flex items-center gap-1 rounded-lg px-3 py-1.5 text-xs font-bold ${mode === "edit" ? "bg-white text-[#4B43C8] shadow-sm" : "text-muted"}`} onClick={() => setMode("edit")}>
                    <Pencil className="h-3.5 w-3.5" /> Edit
                  </button>
                </div>
              </div>
            </div>
            {draft ? (
              <>
                {mode === "preview" ? (
                  <div className="mt-4 max-h-[28rem] overflow-y-auto rounded-2xl border border-line bg-[#F8F7FF] p-4 dark:bg-[#171F2E]">
                    <MarkdownPreview markdown={draft} />
                  </div>
                ) : (
                  <textarea className={`${inputClass} mt-4 font-mono text-[13px]`} rows={16} value={draft} onChange={(event) => setDraft(event.target.value)} />
                )}
                <p className="mt-2 text-xs text-muted">Saving creates an unpublished requisition. The agent cannot publish from chat.</p>
                <div className="mt-3 flex flex-wrap gap-2">
                  <Button kind="secondary" onClick={() => void saveDraft()} disabled={busy}>{busy ? "Saving…" : "Save as requisition"}</Button>
                  <Button kind="secondary" onClick={() => void submitForApproval()} disabled={busy}>Submit for HR</Button>
                  {jobId ? <Link to={"/jobs/" + jobId}><Button>Open job</Button></Link> : null}
                </div>
              </>
            ) : (
              <p className="mt-6 rounded-2xl border border-dashed border-line bg-soft px-4 py-10 text-center text-sm text-muted">
                Send a prompt on the left. A live JD preview will appear here.
              </p>
            )}
          </Card>
          <Card>
            <b>Role brief</b>
            <p className="mt-1 text-sm text-muted">Filled from the conversation. Edit and refresh the preview if a fact is wrong.</p>
            <div className="mt-3 grid gap-3">
              <Field label="Job title"><input className={inputClass} value={brief.title} onChange={(event) => setBrief({ ...brief, title: event.target.value })} placeholder="Senior Backend Engineer" /></Field>
              <Field label="Location"><input className={inputClass} value={brief.location} onChange={(event) => setBrief({ ...brief, location: event.target.value })} placeholder="Bengaluru / Hybrid" /></Field>
              <Field label="Employment type">
                <select className={inputClass} value={brief.employment_type} onChange={(event) => setBrief({ ...brief, employment_type: event.target.value })}>
                  <option value="full_time">Fulltime</option>
                  <option value="contract">Contract</option>
                  <option value="part_time">Part time</option>
                  <option value="intern">Internship</option>
                </select>
              </Field>
              <Field label="Experience"><input className={inputClass} value={brief.experience} onChange={(event) => setBrief({ ...brief, experience: event.target.value })} placeholder="6+ years" /></Field>
              <Field label="Must-have skills"><input className={inputClass} value={brief.required_skills} onChange={(event) => setBrief({ ...brief, required_skills: event.target.value })} placeholder="Python, FastAPI, PostgreSQL" /></Field>
              <Field label="Preferred skills"><input className={inputClass} value={brief.preferred_skills} onChange={(event) => setBrief({ ...brief, preferred_skills: event.target.value })} /></Field>
              <Button kind="secondary" onClick={() => void refreshPreview()} disabled={!brief.title || busy}>{busy ? "Refreshing…" : "Refresh preview"}</Button>
            </div>
          </Card>
        </div>
      </div>
    </section>
  );
}
