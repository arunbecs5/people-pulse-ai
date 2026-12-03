import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { api } from "../lib/api";
import { asRows, cell } from "../lib/demo";
import { Card, DataTable, Kpi, PageHeader, inputClass } from "../components/ui";
import { Status } from "../components/status-badge";
import { QueryState } from "../components/query-state";

export function SkillGaps() {
  const projects = useQuery({ queryKey: ["projects"], queryFn: () => api<Array<{ id: string; name: string }>>("/api/v1/projects") });
  const [projectId, setProjectId] = useState("");
  const query = useQuery({
    queryKey: ["gaps", projectId],
    queryFn: () => api<Record<string, unknown>>("/api/v1/skills/gaps" + (projectId ? `?project_id=${projectId}` : "")),
  });
  const matrix = asRows(query.data?.matrix);
  return (
    <section>
      <PageHeader title="Skill gap analysis" subtitle="Required versus actual proficiency. Manager-validated ratings win over self-assessment. AI-detected years are not proficiency." />
      <select className={`${inputClass} mb-4 max-w-md`} value={projectId} onChange={(event) => setProjectId(event.target.value)}>
        <option value="">Catalogue coverage</option>
        {(projects.data || []).map((project) => <option key={project.id} value={project.id}>{project.name}</option>)}
      </select>
      <QueryState query={query}>
        {query.data && query.data.explanation ? <p className="mb-4 text-sm text-muted">{cell(query.data.explanation)}</p> : null}
        <div className="mb-5 grid gap-3 md:grid-cols-3">
          {asRows(query.data?.team_risks).map((risk) => (
            <Kpi key={cell(risk.skill)} label={cell(risk.skill)} value={cell(risk.risk)} hint={`${cell(risk.holders)} people`} />
          ))}
        </div>
        {matrix.map((person) => (
          <Card key={String(person.employee_id)} className="mb-3">
            <b>{cell(person.first_name)} {cell(person.last_name)}</b>
            <div className="mt-3 overflow-auto">
              <DataTable rows={asRows(person.gaps)} columns={[
                { key: "skill", label: "Skill", render: (row) => cell(row.skill) },
                { key: "required_level", label: "Required", render: (row) => cell(row.required_level) },
                { key: "employee_level", label: "Employee", render: (row) => cell(row.employee_level) },
                { key: "gap", label: "Gap", render: (row) => <Status value={row.gap === "None" ? "validated" : row.gap === "High" ? "failed" : "pending"} /> },
                { key: "validation_status", label: "Validation", render: (row) => cell(row.validation_status) },
              ]} />
            </div>
            {asRows(person.recommendations).length > 0 && <p className="mt-2 text-sm text-muted">Learning: {cell(person.recommendations)}</p>}
          </Card>
        ))}
        {!projectId && <DataTable rows={asRows(query.data?.coverage)} columns={[
          { key: "name", label: "Skill", render: (row) => cell(row.name) },
          { key: "category", label: "Category", render: (row) => cell(row.category) },
          { key: "people", label: "People", render: (row) => cell(row.people) },
        ]} />}
      </QueryState>
    </section>
  );
}
