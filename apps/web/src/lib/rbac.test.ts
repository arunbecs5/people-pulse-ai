import { describe, expect, it } from "vitest";
import { SIDEBAR_ICON_KEYS } from "../components/sidebar";
import { can, isNavActive, NAV, visibleNav } from "./rbac";

describe("permission navigation", () => {
  it("lets an employee open self-service and hides recruitment", () => {
    const user = { roles: ["employee"], permissions: ["employee.read_self", "leave.read", "attendance.read", "skills.catalogue.read", "ai.agent.execute", "knowledge.read", "org.department.read", "notification.read"] };
    const labels = visibleNav(user).map((item) => item.label);
    expect(labels).toContain("Employee Workspace");
    expect(labels).not.toContain("My Team");
    expect(labels).not.toContain("Talent pool");
    expect(can(user, "recruitment.job.publish")).toBe(false);
  });

  it("treats super admin as allowed for every screen permission", () => {
    const user = { roles: ["super_admin"], permissions: [] };
    expect(can(user, "identity.role.manage")).toBe(true);
    expect(visibleNav(user).length).toBeGreaterThan(10);
  });

  it("shows recruiter talent screens and hides users admin", () => {
    const user = {
      roles: ["recruiter"],
      permissions: ["employee.read_self", "recruitment.job.read", "recruitment.candidate.read", "interview.read", "interview.feedback", "offer.read", "ai.agent.execute", "org.department.read", "knowledge.read"],
    };
    const labels = visibleNav(user).map((item) => item.label);
    expect(labels).toContain("Talent pool");
    expect(labels).toContain("Interview feedback");
    expect(labels).toContain("Jobs");
    expect(labels).not.toContain("Users & RBAC");
    expect(labels).not.toContain("Resource Management");
  });

  it("shows the team workspace for managers", () => {
    const user = { roles: ["reporting_manager"], permissions: ["employee.read_self", "employee.read_team"] };
    expect(visibleNav(user).map((item) => item.label)).toContain("My Team");
  });

  it("highlights interview feedback without also highlighting interviews", () => {
    const paths = NAV.map((item) => item.path);
    expect(isNavActive("/interviews/feedback", "/interviews", paths)).toBe(false);
    expect(isNavActive("/interviews/feedback", "/interviews/feedback", paths)).toBe(true);
    expect(isNavActive("/interviews", "/interviews", paths)).toBe(true);
    expect(isNavActive("/interviews", "/interviews/feedback", paths)).toBe(false);
    expect(isNavActive("/interviews/abc/feedback", "/interviews", paths)).toBe(false);
    expect(isNavActive("/interviews/abc/feedback", "/interviews/feedback", paths)).toBe(true);
    expect(isNavActive("/jobs/new", "/jobs", paths)).toBe(true);
    expect(isNavActive("/agent-runs", "/agents", paths)).toBe(false);
  });

  it("assigns a unique icon key to every navigation item", () => {
    const icons = NAV.map((item) => item.icon);
    expect(icons.every(Boolean)).toBe(true);
    expect(new Set(icons).size).toBe(NAV.length);
    expect(NAV.every((item) => SIDEBAR_ICON_KEYS.includes(item.icon))).toBe(true);
  });
});
