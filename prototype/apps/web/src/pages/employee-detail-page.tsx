import { Link, useParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { api } from "../lib/api";
import { cell } from "../lib/demo";
import { Button, Card, DataTable, PageHeader } from "../components/ui";
import { Status } from "../components/status-badge";
import { QueryState } from "../components/query-state";
import { ViewResumeButton } from "../components/resume-viewer";
import { downloadAttachment } from "../lib/files";

type EmployeeDetail = Record<string, unknown> & {
  resumes?: Record<string, unknown>[];
  skills?: Record<string, unknown>[];
  work_history?: Record<string, unknown>[];
};

export function EmployeeDetail() {
  const { employeeId } = useParams();
  const query = useQuery({
    queryKey: ["/api/v1/employees", employeeId],
    enabled: Boolean(employeeId),
    queryFn: () => api<EmployeeDetail>("/api/v1/employees/" + employeeId),
  });
  const employee = query.data;
  return (
    <section className="space-y-5">
      <PageHeader
        title={employee ? `${cell(employee.first_name)} ${cell(employee.last_name)}` : "Employee"}
        subtitle="Profile, attached resume, and confirmed skills for this employee record."
        actions={<Link to="/employees" className="text-sm font-semibold text-primary">Back to directory</Link>}
      />
      <QueryState query={query}>
        {employee ? (
          <>
            <Card>
              <div className="grid gap-3 text-sm md:grid-cols-3">
                <div>Employee ID<br /><b>{cell(employee.employee_code)}</b></div>
                <div>Work email<br /><b>{cell(employee.work_email)}</b></div>
                <div>Department<br /><b>{cell(employee.department)}</b></div>
                <div>Designation<br /><b>{cell(employee.designation)}</b></div>
                <div>Manager<br /><b>{cell(employee.manager_name)}</b></div>
                <div>Status<br /><Status value={employee.status} /></div>
              </div>
            </Card>
            <h2 className="text-sm font-bold">Attached resume</h2>
            <DataTable
              rows={employee.resumes || []}
              columns={[
                { key: "file_name", label: "File", render: (row) => cell(row.file_name) },
                { key: "created_at", label: "Uploaded", render: (row) => cell(row.created_at) },
                { key: "scan_status", label: "Scan", render: (row) => cell(row.scan_status) },
                { key: "id", label: "Open", render: (row) => (
                  <div className="flex flex-wrap gap-2">
                    <ViewResumeButton path={"/api/v1/employees/" + employeeId + "/resumes/" + row.id + "/content"} fileName={String(row.file_name || "resume")} />
                    <Button kind="secondary" onClick={() => downloadAttachment("/api/v1/employees/" + employeeId + "/resumes/" + row.id + "/content", String(row.file_name || "resume"))}>Download</Button>
                  </div>
                ) },
              ]}
              emptyTitle="No resume attached"
              emptyBody="This employee has not uploaded a resume yet."
            />
            <h2 className="text-sm font-bold">Skills</h2>
            <DataTable rows={employee.skills || []} columns={[
              { key: "name", label: "Skill", render: (row) => cell(row.name) },
              { key: "validation_status", label: "Status", render: (row) => <Status value={row.validation_status} /> },
            ]} emptyTitle="No skills on file" emptyBody="Skills appear after resume confirmation or self-service updates." />
          </>
        ) : null}
      </QueryState>
    </section>
  );
}
