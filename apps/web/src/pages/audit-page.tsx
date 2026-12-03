import { cell } from "../lib/demo";
import { ModulePage } from "../components/module-page";

export function Audit() {
  return (
    <ModulePage
      title="Audit Trail"
      subtitle="Business and security events recorded by the domain services."
      path="/api/v1/audit-events"
      overview="Actor, action, entity, and outcome. AI drafts are labeled as requiring human review."
      columns={[
        { key: "occurred_at", label: "When", render: (row) => cell(row.occurred_at) },
        { key: "actor_type", label: "Actor", render: (row) => cell(row.actor_type) },
        { key: "action", label: "Event", render: (row) => cell(row.action) },
        { key: "entity_type", label: "Entity", render: (row) => cell(row.entity_type) },
      ]}
    />
  );
}
