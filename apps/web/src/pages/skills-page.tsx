import { cell, person } from "../lib/demo";
import { DataTable, PageHeader } from "../components/ui";
import { useRows } from "../hooks/use-rows";
import { Status } from "../components/status-badge";
import { QueryState } from "../components/query-state";
import { OverviewCard } from "../components/overview-card";

export function Skills() {
  const catalogue = useRows("/api/v1/skills");
  const profiles = useRows("/api/v1/skills/profiles");
  return (
    <section className="space-y-6">
      <PageHeader title="Skills & Learning" subtitle="Catalogue, employee skill rows, and validation status. AI-detected years stay separate from manager ratings." />
      <OverviewCard title="Module overview" body="Technical and soft skills, proficiency, evidence, and manager validation." />
      <h2 className="text-sm font-bold">Employee skill profiles</h2>
      <QueryState query={profiles}>
        <DataTable rows={profiles.data || []} columns={[
          { key: "name", label: "Employee", render: person },
          { key: "skill", label: "Skill", render: (row) => cell(row.name) },
          { key: "skill_type", label: "Type", render: (row) => cell(row.skill_type) },
          { key: "self_proficiency", label: "Self", render: (row) => cell(row.self_proficiency) },
          { key: "manager_proficiency", label: "Manager", render: (row) => cell(row.manager_proficiency) },
          { key: "validation_status", label: "Validation", render: (row) => <Status value={row.validation_status} /> },
        ]} />
      </QueryState>
      <h2 className="text-sm font-bold">Skills catalogue</h2>
      <QueryState query={catalogue}>
        <DataTable rows={catalogue.data || []} columns={[
          { key: "name", label: "Skill", render: (row) => cell(row.name) },
          { key: "skill_type", label: "Type", render: (row) => cell(row.skill_type) },
          { key: "category", label: "Category", render: (row) => cell(row.category) },
          { key: "is_active", label: "Active", render: (row) => cell(row.is_active) },
        ]} />
      </QueryState>
    </section>
  );
}
