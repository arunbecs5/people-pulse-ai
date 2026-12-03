import { FormEvent } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { api } from "../lib/api";
import { cell, person } from "../lib/demo";
import { Button, Card, DataTable, Field, PageHeader, inputClass } from "../components/ui";
import { useRows } from "../hooks/use-rows";
import { Status } from "../components/status-badge";
import { QueryState } from "../components/query-state";
import { ModuleBody } from "../components/module-page";

export function Attendance() {
  const client = useQueryClient();
  const regularizations = useRows("/api/v1/attendance/regularizations");
  async function punch(path: string) {
    await api(path, { method: "POST", body: "{}" });
    await client.invalidateQueries({ queryKey: ["/api/v1/attendance"] });
  }
  async function requestCorrection(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    const workDate = String(data.get("work_date") || "");
    await api("/api/v1/attendance/regularizations", {
      method: "POST",
      body: JSON.stringify({
        work_date: workDate,
        requested_check_in: workDate ? `${workDate}T09:30:00` : null,
        requested_check_out: workDate ? `${workDate}T18:30:00` : null,
        reason: data.get("reason"),
      }),
    });
    await client.invalidateQueries({ queryKey: ["/api/v1/attendance/regularizations"] });
  }
  return (
    <section className="space-y-5">
      <PageHeader
        title="Attendance"
        subtitle="Check-in, imported punches, and corrections. AI cannot change attendance without the approval workflow."
        actions={
          <div className="flex gap-2">
            <Button onClick={() => punch("/api/v1/attendance/check-in")}>Check in</Button>
            <Button kind="secondary" onClick={() => punch("/api/v1/attendance/check-out")}>Check out</Button>
          </div>
        }
      />
      <ModuleBody path="/api/v1/attendance" overview="Daily attendance, shift times, late marks, and missing punches." columns={[
        { key: "name", label: "Employee", render: person },
        { key: "work_date", label: "Date", render: (row) => cell(row.work_date) },
        { key: "check_in", label: "In", render: (row) => cell(row.check_in) },
        { key: "check_out", label: "Out", render: (row) => cell(row.check_out) },
        { key: "source", label: "Source", render: (row) => cell(row.source) },
        { key: "status", label: "Status", render: (row) => <Status value={row.status} /> },
      ]} />
      <Card>
        <b>Attendance regularization</b>
        <p className="mt-1 text-sm text-muted">Original punches stay until a manager (and HR when required) approves the correction.</p>
        <form className="mt-3 grid gap-3 md:grid-cols-4" onSubmit={requestCorrection}>
          <Field label="Work date"><input name="work_date" type="date" className={inputClass} required /></Field>
          <div className="md:col-span-2"><Field label="Reason"><input name="reason" className={inputClass} required /></Field></div>
          <div className="flex items-end"><Button type="submit">Request correction</Button></div>
        </form>
      </Card>
      <QueryState query={regularizations}>
        <DataTable rows={regularizations.data || []} columns={[
          { key: "name", label: "Employee", render: person },
          { key: "work_date", label: "Date", render: (row) => cell(row.work_date) },
          { key: "reason", label: "Reason", render: (row) => cell(row.reason) },
          { key: "status", label: "Status", render: (row) => <Status value={row.status} /> },
          { key: "id", label: "Decision", render: (row) => (
            <div className="flex gap-2">
              <Button kind="secondary" onClick={async () => { await api("/api/v1/attendance/regularizations/" + row.id + "/decision", { method: "POST", body: JSON.stringify({ decision: "approve" }) }); await client.invalidateQueries({ queryKey: ["/api/v1/attendance/regularizations"] }); await client.invalidateQueries({ queryKey: ["/api/v1/attendance"] }); }}>Approve</Button>
              <Button kind="danger" onClick={async () => { await api("/api/v1/attendance/regularizations/" + row.id + "/decision", { method: "POST", body: JSON.stringify({ decision: "reject" }) }); await client.invalidateQueries({ queryKey: ["/api/v1/attendance/regularizations"] }); }}>Reject</Button>
            </div>
          ) },
        ]} />
      </QueryState>
    </section>
  );
}
