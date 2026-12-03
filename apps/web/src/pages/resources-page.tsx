import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { api } from "../lib/api";
import { cell, person } from "../lib/demo";
import { Card, DataTable, inputClass } from "../components/ui";
import { Status } from "../components/status-badge";
import { ModulePage } from "../components/module-page";

export function Resources() {
  const projects = useQuery({ queryKey: ["projects"], queryFn: () => api<Array<{ id: string; name: string }>>("/api/v1/projects") });
  const [projectId, setProjectId] = useState("");
  const matches = useQuery({
    queryKey: ["resource-match", projectId],
    enabled: Boolean(projectId),
    queryFn: () => api<{ matches: Array<Record<string, unknown>>; requirements: Array<Record<string, unknown>> }>("/api/v1/resources/match?project_id=" + projectId),
  });
  return (
    <section className="space-y-6">
      <ModulePage
        title="Resource Management"
        subtitle="Allocations are proposed until an authorized person confirms them."
        path="/api/v1/allocations"
        overview="Billable allocation, bench, backups, and conflict checks."
        columns={[
          { key: "name", label: "Resource", render: person },
          { key: "project_name", label: "Project", render: (row) => cell(row.project_name) },
          { key: "allocation_pct", label: "Allocation", render: (row) => `${cell(row.allocation_pct)}%` },
          { key: "billable", label: "Billable", render: (row) => cell(row.billable) },
          { key: "start_date", label: "From", render: (row) => `${cell(row.start_date)} – ${cell(row.end_date)}` },
          { key: "status", label: "Status", render: (row) => <Status value={row.status} /> },
        ]}
      />
      <Card>
        <b>Project skill matching</b>
        <p className="mt-1 text-sm text-muted">Recommendations are explainable. A resource manager still confirms allocation.</p>
        <select className={`${inputClass} mt-3`} value={projectId} onChange={(event) => setProjectId(event.target.value)}>
          <option value="">Select a project</option>
          {(projects.data || []).map((project) => <option key={project.id} value={project.id}>{project.name}</option>)}
        </select>
        {matches.data && (
          <div className="mt-4 overflow-auto">
            <DataTable rows={matches.data.matches} columns={[
              { key: "name", label: "Employee", render: person },
              { key: "fit", label: "Fit", render: (row) => cell(row.fit) },
              { key: "available_pct", label: "Available", render: (row) => `${cell(row.available_pct)}%` },
              { key: "matched_skills", label: "Matched", render: (row) => cell(row.matched_skills) },
              { key: "missing_skills", label: "Missing", render: (row) => cell(row.missing_skills) },
            ]} />
          </div>
        )}
      </Card>
    </section>
  );
}
