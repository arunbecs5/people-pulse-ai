import { FormEvent, useEffect, useRef, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { useMutation, useQuery } from "@tanstack/react-query";
import { api, ApiError } from "../lib/api";
import { cell } from "../lib/demo";
import { useSession } from "../stores/session";
import { Badge, Button, Card, ChatLoadingBubble, Field, PageHeader, inputClass } from "../components/ui";
import { MarkdownBody } from "../components/markdown";

function suggestedPrompts(roles: string[]) {
  if (roles.includes("employee") && !roles.some((role) => ["manager", "hr", "recruiter", "super_admin", "admin"].includes(role))) {
    return ["How many leave days do I have?", "Apply leave tomorrow", "Show my attendance this month", "What is the leave policy?"];
  }
  if (roles.includes("recruiter") || roles.includes("hiring_manager")) {
    return ["List out jobs", "Summarize the recruitment pipeline", "Schedule an interview tomorrow at 10:00 for the open application. Technical round with Priya Sharma.", "Show candidates who have interviews scheduled"];
  }
  if (roles.includes("manager") || roles.includes("resource_manager")) {
    return ["Show pending approvals for my team", "Find available Python developers", "Show skill gaps in my team"];
  }
  return ["Show pending approvals for my team", "Find available Python developers", "What does the leave policy say?", "Apply leave tomorrow"];
}

type ChatItem = {
  role: "user" | "agent";
  text: string;
  agent?: string;
  agent_name?: string;
  auto_routed?: boolean;
  tools?: Array<Record<string, unknown>>;
  plan?: Record<string, unknown> | null;
  approval_id?: string;
  status?: string;
};

function replyText(payload: Record<string, unknown>): string {
  const value = payload.reply ?? payload.text;
  return typeof value === "string" && value.trim() ? value : "The agent did not return a reply.";
}

export function AiWorkspace() {
  const user = useSession((state) => state.user);
  const [searchParams] = useSearchParams();
  const agents = useQuery({ queryKey: ["agents"], queryFn: () => api<Array<Record<string, unknown>>>("/api/v1/agents") });
  const models = useQuery({ queryKey: ["models"], queryFn: () => api<Array<Record<string, unknown>>>("/api/v1/models") });
  const [agentCode, setAgentCode] = useState(searchParams.get("agent") || "auto");
  const [modelName, setModelName] = useState("");
  const [prompt, setPrompt] = useState(searchParams.get("prompt") || "Summarize the recruitment pipeline");
  const [history, setHistory] = useState<ChatItem[]>([]);
  const started = useRef(false);
  const sending = useRef(false);
  const threadRef = useRef<HTMLDivElement>(null);
  const bottomRef = useRef<HTMLDivElement>(null);
  const selected = (agents.data || []).find((agent) => agent.code === agentCode);
  const mutation = useMutation({
    mutationFn: (message: string) => {
      const agent = searchParams.get("agent") || agentCode;
      return api<Record<string, unknown>>("/api/v1/agents/execute", {
        method: "POST",
        body: JSON.stringify({
          message,
          agent_code: agent === "auto" ? undefined : agent,
          model_name: modelName || undefined,
        }),
      });
    },
    onSuccess: (data) => setHistory((current) => [...current, {
      role: "agent",
      text: replyText(data),
      agent: String(data.agent || ""),
      agent_name: String(data.agent_name || "Agent"),
      auto_routed: Boolean(data.auto_routed),
      tools: Array.isArray(data.tools) ? data.tools as Array<Record<string, unknown>> : [],
      plan: data.plan && typeof data.plan === "object" ? data.plan as Record<string, unknown> : null,
      approval_id: data.approval_id ? String(data.approval_id) : "",
      status: String(data.status || ""),
    }]),
    onError: (error) => setHistory((current) => [...current, { role: "agent", text: error instanceof ApiError ? error.message : "The agent request failed", status: "failed" }]),
    onSettled: () => {
      sending.current = false;
    },
  });
  function send(message: string) {
    const text = message.trim();
    if (!text || mutation.isPending || sending.current) return;
    sending.current = true;
    setHistory((current) => [...current, { role: "user", text }]);
    mutation.mutate(text);
  }
  useEffect(() => {
    const initial = searchParams.get("prompt");
    if (!initial || started.current) return;
    started.current = true;
    send(initial);
  }, [searchParams]);
  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [history, mutation.isPending]);
  return (
    <section>
      <PageHeader title="AI Workspace" subtitle="The prompt picks the specialist agent unless you lock one. Replies are written in plain language from live tool results. Hiring, publishing, and allocations stay with people." />
      <div className="grid gap-4 lg:grid-cols-3">
        <div className="rounded-2xl border border-line bg-white p-5 shadow-card lg:col-span-2 dark:border-[#344052] dark:bg-[#1B2432]">
          <div className="grid gap-3 md:grid-cols-2">
            <Field label="Agent">
              <select className={inputClass} value={agentCode} onChange={(event) => setAgentCode(event.target.value)}>
                <option value="auto">Auto — match the prompt</option>
                {(agents.data || []).map((agent) => <option key={String(agent.code)} value={String(agent.code)}>{cell(agent.name)}</option>)}
              </select>
            </Field>
            <Field label="Configured model">
              <select className={inputClass} value={modelName} onChange={(event) => setModelName(event.target.value)}>
                <option value="">Use agent default</option>
                {(models.data || []).map((model) => <option key={String(model.id)} value={String(model.name)}>{cell(model.name)} · {cell(model.provider)}</option>)}
              </select>
            </Field>
          </div>
          {agentCode === "auto" ? <p className="mt-3 text-sm text-muted">The workspace classifies the question and runs the matching specialist, using that agent&apos;s tools and prompt.</p> : selected ? <p className="mt-3 text-sm text-muted">{cell(selected.description)}</p> : null}
          <div ref={threadRef} className="mt-4 min-h-40 max-h-[28rem] space-y-3 overflow-y-auto pr-1" aria-busy={mutation.isPending}>
            {history.length === 0 && !mutation.isPending && <p className="text-sm text-muted">Ask a question. Agents cannot hire, publish, or allocate on their own.</p>}
            {history.map((item, index) => (
              <div key={index} className={`rounded-xl p-3 text-[15px] ${item.role === "user" ? "bg-soft" : "bg-canvas dark:bg-[#242337]"}`}>
                <div className="mb-1 flex flex-wrap items-center gap-2 text-xs font-bold uppercase tracking-wide text-muted">
                  <span>{item.role === "user" ? "You" : item.agent_name || "Agent"}</span>
                  {item.role === "agent" && item.agent ? <Badge>{item.auto_routed ? `Routed · ${item.agent.replaceAll("_", " ")}` : item.agent.replaceAll("_", " ")}</Badge> : null}
                </div>
                <MarkdownBody markdown={item.text} />
                {Array.isArray(item.tools) && item.tools.length > 0 && (
                  <div className="mt-3 space-y-1 text-sm">
                    <b>Tool execution</b>
                    {item.tools.map((tool, toolIndex) => (
                      <div key={toolIndex} className="rounded-lg border border-line px-2 py-1 dark:border-[#344052]">{cell(tool.tool)} · {cell(tool.status)} · {cell(tool.duration_ms)} ms</div>
                    ))}
                  </div>
                )}
                {item.plan ? (
                  <div className="mt-3 space-y-2 text-sm">
                    <div className="rounded-lg border border-amber-200 bg-amber-50 p-3 text-amber-900 dark:border-amber-900 dark:bg-amber-950/40 dark:text-amber-100">
                      <b>Confirmation required</b>
                      <p className="mt-1">{cell(item.plan.summary)}</p>
                      <p className="mt-1 text-xs">{cell(item.plan.method)} {cell(item.plan.path)}</p>
                    </div>
                    {item.approval_id ? (
                      <Button onClick={async () => {
                        const result = await api<Record<string, unknown>>("/api/v1/agents/confirm", { method: "POST", body: JSON.stringify({ approval_id: item.approval_id }) });
                        setHistory((current) => [...current, { role: "agent", text: "Confirmed. The domain service accepted the request. Status: " + cell(result.status) }]);
                      }}>Confirm and submit</Button>
                    ) : null}
                  </div>
                ) : null}
              </div>
            ))}
            {mutation.isPending ? <ChatLoadingBubble label="Running tools and the model" /> : null}
            <div ref={bottomRef} />
          </div>
          <form className="mt-3 flex gap-2" onSubmit={(event: FormEvent) => { event.preventDefault(); send(prompt); }}>
            <input className={inputClass} value={prompt} onChange={(event) => setPrompt(event.target.value)} disabled={mutation.isPending} />
            <Button type="submit" disabled={mutation.isPending || !prompt.trim()}>{mutation.isPending ? "Running…" : "Send"}</Button>
          </form>
          <div className="mt-3 flex flex-wrap gap-2">
            {suggestedPrompts(user?.roles || []).map((item) => (
              <Button key={item} kind="secondary" disabled={mutation.isPending} onClick={() => { setPrompt(item); send(item); }}>{item}</Button>
            ))}
          </div>
        </div>
        <Card>
          <b className="text-base">Execution notes</b>
          <p className="mt-2 text-sm text-muted">Auto-routing uses the prompt. Tools run with your token. Knowledge answers include citations when retrieval hits.</p>
          <div className="mt-4 space-y-3 text-sm">
            {(agents.data || []).slice(0, 8).map((agent) => (
              <button key={String(agent.code)} className={`block w-full rounded-xl p-3 text-left ${agentCode === agent.code ? "bg-soft" : "bg-canvas dark:bg-[#242337]"}`} onClick={() => setAgentCode(String(agent.code))}>
                <b>{cell(agent.name)}</b>
                <div className="text-muted">{cell(agent.allowed_roles)}</div>
              </button>
            ))}
          </div>
        </Card>
      </div>
    </section>
  );
}
