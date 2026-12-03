import { cell } from "../lib/demo";
import { Status } from "../components/status-badge";
import { ModulePage } from "../components/module-page";

export function Integrations() {
  return (
    <ModulePage
      title="Integrations"
      subtitle="Providers stay disconnected until a secret reference and adapter are configured."
      path="/api/v1/integrations"
      overview="Biometric, calendar, email, and payroll adapters. Secrets are references, not plaintext."
      columns={[
        { key: "name", label: "Provider", render: (row) => cell(row.name) },
        { key: "category", label: "Category", render: (row) => cell(row.category) },
        { key: "enabled", label: "Enabled", render: (row) => cell(row.enabled) },
        { key: "status", label: "Status", render: (row) => <Status value={row.status} /> },
      ]}
    />
  );
}
