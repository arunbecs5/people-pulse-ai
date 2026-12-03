import { FormEvent, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { api, ApiError } from "../lib/api";
import { asRows, cell } from "../lib/demo";
import { Button, Card, DataTable, ErrorNote, Field, PageHeader, inputClass } from "../components/ui";
import { useRows } from "../hooks/use-rows";
import { Status } from "../components/status-badge";
import { QueryState } from "../components/query-state";

export function Offers() {
  const client = useQueryClient();
  const offers = useRows("/api/v1/offers");
  const tasks = useRows("/api/v1/onboarding-tasks");
  const applications = useQuery({ queryKey: ["applications"], queryFn: () => api<unknown>("/api/v1/applications") });
  const [error, setError] = useState("");
  const [createdEmployee, setCreatedEmployee] = useState<Record<string, unknown> | null>(null);
  async function createOffer(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    await api("/api/v1/offers", {
      method: "POST",
      body: JSON.stringify({ application_id: data.get("application_id"), joining_date: data.get("joining_date") || null, content_md: data.get("content_md") }),
    });
    await client.invalidateQueries({ queryKey: ["/api/v1/offers"] });
  }
  async function act(path: string, body?: Record<string, unknown>) {
    setError("");
    try {
      const result = await api<Record<string, unknown>>(path, { method: "POST", body: body ? JSON.stringify(body) : "{}" });
      if (result?.employee_code) setCreatedEmployee(result);
      await client.invalidateQueries({ queryKey: ["/api/v1/offers"] });
      await client.invalidateQueries({ queryKey: ["/api/v1/onboarding-tasks"] });
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "The request failed");
    }
  }
  return (
    <section className="space-y-5">
      <PageHeader title="Offers & Onboarding" subtitle="Compensation is hidden unless your role can read it. AI cannot approve or release an offer." />
      {error ? <ErrorNote message={error} /> : null}
      {createdEmployee ? (
        <Card>
          <b>Employee created</b>
          <p className="mt-1 text-sm">Code {cell(createdEmployee.employee_code)}. Temporary password {cell(createdEmployee.temporary_password)}. Share it out of band; it is not stored in plaintext.</p>
        </Card>
      ) : null}
      <Card>
        <b>Prepare offer</b>
        <form className="mt-3 grid gap-3 md:grid-cols-3" onSubmit={createOffer}>
          <Field label="Application">
            <select name="application_id" className={inputClass} required>
              {asRows(applications.data).map((row) => <option key={String(row.id)} value={String(row.id)}>{cell(row.full_name)} · {cell(row.title)}</option>)}
            </select>
          </Field>
          <Field label="Joining date"><input name="joining_date" type="date" className={inputClass} /></Field>
          <div className="md:col-span-3"><Field label="Draft letter"><input name="content_md" className={inputClass} defaultValue="Offer letter draft. Review compensation and joining details before approval." /></Field></div>
          <Button type="submit">Submit for approval</Button>
        </form>
      </Card>
      <QueryState query={offers}>
        <DataTable rows={offers.data || []} columns={[
          { key: "full_name", label: "Candidate", render: (row) => cell(row.full_name) },
          { key: "title", label: "Role", render: (row) => cell(row.title) },
          { key: "joining_date", label: "Joining", render: (row) => cell(row.joining_date) },
          { key: "status", label: "Status", render: (row) => <Status value={row.status} /> },
          { key: "id", label: "Actions", render: (row) => (
            <div className="flex flex-wrap gap-2">
              <Button kind="secondary" onClick={() => act("/api/v1/offers/" + row.id + "/decision", { decision: "approve" })}>Approve</Button>
              <Button kind="danger" onClick={() => act("/api/v1/offers/" + row.id + "/decision", { decision: "reject" })}>Reject</Button>
              <Button kind="secondary" onClick={() => act("/api/v1/offers/" + row.id + "/send")}>Release</Button>
              <Button kind="secondary" onClick={() => act("/api/v1/offers/" + row.id + "/response", { decision: "accepted" })}>Accept</Button>
              <Button kind="secondary" onClick={() => act("/api/v1/offers/" + row.id + "/response", { decision: "rejected" })}>Decline</Button>
              <Button kind="secondary" onClick={() => act("/api/v1/offers/" + row.id + "/convert-to-employee")}>Create employee</Button>
            </div>
          ) },
        ]} />
      </QueryState>
      <h2 className="text-sm font-bold">Onboarding tasks</h2>
      <QueryState query={tasks}>
        <DataTable rows={tasks.data || []} columns={[
          { key: "title", label: "Task", render: (row) => cell(row.title) },
          { key: "owner_role", label: "Owner", render: (row) => cell(row.owner_role) },
          { key: "due_date", label: "Due", render: (row) => cell(row.due_date) },
          { key: "status", label: "Status", render: (row) => <Status value={row.status} /> },
          { key: "id", label: "Complete", render: (row) => <Button kind="secondary" onClick={() => act("/api/v1/onboarding-tasks/" + row.id + "/complete")}>Done</Button> },
        ]} />
      </QueryState>
    </section>
  );
}
