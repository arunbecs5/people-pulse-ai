export type SessionUser = {
  sub: string;
  email: string;
  name: string;
  employee_id?: string | null;
  roles: string[];
  permissions: string[];
  scope_type: string;
};

export type NavItem = {
  path: string;
  label: string;
  group: string;
  icon: string;
  anyOf: string[];
};

export const NAV: NavItem[] = [
  { path: "/", label: "Overview", group: "Workspace", icon: "overview", anyOf: ["employee.read_self", "ai.agent.execute"] },
  { path: "/ai", label: "AI Workspace", group: "Workspace", icon: "ai", anyOf: ["ai.agent.execute"] },
  { path: "/workspace", label: "Employee Workspace", group: "Workspace", icon: "workspace", anyOf: ["employee.read_self", "employee.update_self"] },
  { path: "/employees", label: "Employees", group: "People", icon: "employees", anyOf: ["employee.read", "employee.read_team", "employee.read_self"] },
  { path: "/team", label: "My Team", group: "People", icon: "team", anyOf: ["employee.read_team"] },
  { path: "/attendance", label: "Attendance", group: "People", icon: "attendance", anyOf: ["attendance.read", "attendance.read_team"] },
  { path: "/leave", label: "Leave Management", group: "People", icon: "leave", anyOf: ["leave.read", "leave.read_team"] },
  { path: "/skills", label: "Skills & Learning", group: "People", icon: "skills", anyOf: ["skills.catalogue.read", "skills.update_self"] },
  { path: "/gaps", label: "Skill Gaps", group: "People", icon: "gaps", anyOf: ["skills.read", "skills.read_team"] },
  { path: "/organization", label: "Organization", group: "People", icon: "organization", anyOf: ["org.department.read"] },
  { path: "/jobs", label: "Jobs", group: "Talent Acquisition", icon: "jobs", anyOf: ["recruitment.job.read"] },
  { path: "/candidates", label: "Talent pool", group: "Talent Acquisition", icon: "candidates", anyOf: ["recruitment.candidate.read"] },
  { path: "/interviews", label: "Interviews", group: "Talent Acquisition", icon: "interviews", anyOf: ["interview.read", "interview.feedback", "interview.schedule"] },
  { path: "/interviews/feedback", label: "Interview feedback", group: "Talent Acquisition", icon: "feedback", anyOf: ["interview.feedback"] },
  { path: "/workflows", label: "Interview Workflows", group: "Talent Acquisition", icon: "workflows", anyOf: ["interview.schedule", "recruitment.job.read"] },
  { path: "/offers", label: "Offers & Onboarding", group: "Talent Acquisition", icon: "offers", anyOf: ["offer.read", "onboarding.manage"] },
  { path: "/clients", label: "Clients & Projects", group: "Service Delivery", icon: "clients", anyOf: ["delivery.client.read", "delivery.project.read"] },
  { path: "/resources", label: "Resource Management", group: "Service Delivery", icon: "resources", anyOf: ["resource.read", "resource.allocate"] },
  { path: "/utilization", label: "Utilization & Forecast", group: "Service Delivery", icon: "utilization", anyOf: ["resource.read", "resource.forecast"] },
  { path: "/knowledge", label: "Knowledge Base", group: "AI & Knowledge", icon: "knowledge", anyOf: ["knowledge.read", "knowledge.manage"] },
  { path: "/documents", label: "Document Intelligence", group: "AI & Knowledge", icon: "documents", anyOf: ["knowledge.read", "knowledge.summarize", "knowledge.manage"] },
  { path: "/training", label: "Training Pipelines", group: "AI & Knowledge", icon: "training", anyOf: ["training.read", "training.manage"] },
  { path: "/models", label: "Model Management", group: "AI & Knowledge", icon: "models", anyOf: ["model.read", "training.read", "ai.agent.manage"] },
  { path: "/agents", label: "AI Agents", group: "AI & Knowledge", icon: "agents", anyOf: ["ai.agent.read", "ai.agent.manage", "ai.agent.execute"] },
  { path: "/agent-runs", label: "Agent Runs", group: "AI & Knowledge", icon: "runs", anyOf: ["ai.run.read", "ai.agent.manage"] },
  { path: "/policies", label: "Policies & Approvals", group: "Administration", icon: "policies", anyOf: ["leave.approve", "attendance.approve", "recruitment.job.approve", "offer.approve", "resource.approve"] },
  { path: "/users", label: "Users & RBAC", group: "Administration", icon: "users", anyOf: ["identity.user.read", "identity.role.manage"] },
  { path: "/integrations", label: "Integrations", group: "Administration", icon: "integrations", anyOf: ["integration.manage", "org.settings.manage", "mcp.read"] },
  { path: "/audit", label: "Audit Trail", group: "Administration", icon: "audit", anyOf: ["audit.read"] },
  { path: "/settings", label: "Settings", group: "Administration", icon: "settings", anyOf: ["org.settings.manage"] },
];

export function can(user: Pick<SessionUser, "roles" | "permissions"> | null, ...codes: string[]) {
  if (!user) return false;
  if (user.roles.includes("super_admin")) return true;
  return codes.some((code) => user.permissions.includes(code));
}

export function visibleNav(user: SessionUser | null) {
  return NAV.filter((item) => can(user, ...item.anyOf));
}

const INTERVIEW_FEEDBACK_DETAIL = /^\/interviews\/[^/]+\/feedback(?:\/|$)/;

export function isNavActive(pathname: string, itemPath: string, allPaths: string[] = NAV.map((item) => item.path)) {
  if (itemPath === "/") return pathname === "/";
  if (INTERVIEW_FEEDBACK_DETAIL.test(pathname)) {
    return itemPath === "/interviews/feedback";
  }
  const matches = pathname === itemPath || pathname.startsWith(`${itemPath}/`);
  if (!matches) return false;
  return !allPaths.some((other) => other !== itemPath && other.startsWith(`${itemPath}/`) && (pathname === other || pathname.startsWith(`${other}/`)));
}
