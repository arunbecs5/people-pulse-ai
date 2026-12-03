import { useEffect, useMemo, useState } from "react";
import { NavLink, useLocation } from "react-router-dom";
import {
  Activity,
  BookOpen,
  Bot,
  Boxes,
  Briefcase,
  Building2,
  CalendarDays,
  BarChart3,
  ChevronDown,
  ChevronLeft,
  ChevronRight,
  ClipboardCheck,
  Clock,
  Contact,
  FileBadge,
  FileSearch,
  FlaskConical,
  Gauge,
  GraduationCap,
  Handshake,
  KeyRound,
  LayoutDashboard,
  ListChecks,
  MessagesSquare,
  Network,
  PanelsTopLeft,
  Plug,
  ScrollText,
  Settings,
  ShieldCheck,
  Sparkles,
  UserRound,
  Users,
  UsersRound,
  type LucideIcon,
} from "lucide-react";
import { isNavActive, type NavItem } from "../lib/rbac";
import { useSession } from "../stores/session";
import { initials } from "./charts";

const ITEM_ICONS: Record<string, LucideIcon> = {
  overview: LayoutDashboard,
  ai: Sparkles,
  workspace: UserRound,
  employees: Users,
  team: UsersRound,
  attendance: Clock,
  leave: CalendarDays,
  skills: GraduationCap,
  gaps: BarChart3,
  organization: Building2,
  jobs: Briefcase,
  candidates: Contact,
  interviews: MessagesSquare,
  feedback: ClipboardCheck,
  workflows: ListChecks,
  offers: FileBadge,
  clients: Handshake,
  resources: Network,
  utilization: Gauge,
  knowledge: BookOpen,
  documents: FileSearch,
  training: FlaskConical,
  models: Boxes,
  agents: Bot,
  runs: Activity,
  policies: ShieldCheck,
  users: KeyRound,
  integrations: Plug,
  audit: ScrollText,
  settings: Settings,
};

const GROUP_ICONS: Record<string, LucideIcon> = {
  Workspace: PanelsTopLeft,
  People: Users,
  "Talent Acquisition": Briefcase,
  "Service Delivery": Network,
  "AI & Knowledge": Sparkles,
  Administration: Settings,
};

const COLLAPSED_KEY = "pp-sidebar-collapsed";
const GROUPS_KEY = "pp-sidebar-groups";

function readCollapsed() {
  return localStorage.getItem(COLLAPSED_KEY) === "1";
}

function readClosedGroups(): string[] {
  try {
    const raw = JSON.parse(localStorage.getItem(GROUPS_KEY) || "[]");
    return Array.isArray(raw) ? raw.filter((item) => typeof item === "string") : [];
  } catch {
    return [];
  }
}

function Icon({ name, className = "h-[18px] w-[18px]" }: { name: string; className?: string }) {
  const Glyph = ITEM_ICONS[name] || LayoutDashboard;
  return <Glyph className={className} strokeWidth={1.9} aria-hidden="true" />;
}

function GroupIcon({ name }: { name: string }) {
  const Glyph = GROUP_ICONS[name] || PanelsTopLeft;
  return <Glyph className="h-3.5 w-3.5" strokeWidth={2} aria-hidden="true" />;
}

export function Sidebar({
  items,
  mobileOpen,
  onCloseMobile,
}: {
  items: NavItem[];
  mobileOpen: boolean;
  onCloseMobile: () => void;
}) {
  const user = useSession((state) => state.user);
  const location = useLocation();
  const groups = useMemo(() => {
    const map = new Map<string, NavItem[]>();
    items.forEach((item) => map.set(item.group, [...(map.get(item.group) || []), item]));
    return [...map.entries()];
  }, [items]);
  const [collapsed, setCollapsed] = useState(readCollapsed);
  const [closedGroups, setClosedGroups] = useState<string[]>(readClosedGroups);
  const compact = collapsed && !mobileOpen;
  const navPaths = useMemo(() => items.map((item) => item.path), [items]);
  const activeGroup = items.find((item) => isNavActive(location.pathname, item.path, navPaths))?.group;

  useEffect(() => {
    if (activeGroup) {
      setClosedGroups((current) => current.filter((group) => group !== activeGroup));
    }
  }, [activeGroup]);

  useEffect(() => {
    localStorage.setItem(COLLAPSED_KEY, collapsed ? "1" : "0");
  }, [collapsed]);

  useEffect(() => {
    localStorage.setItem(GROUPS_KEY, JSON.stringify(closedGroups));
  }, [closedGroups]);

  function toggleGroup(group: string) {
    setClosedGroups((current) => (current.includes(group) ? current.filter((item) => item !== group) : [...current, group]));
  }

  return (
    <aside
      className={`sidebar-navy fixed inset-y-0 z-40 flex flex-col text-white transition-[width,transform] duration-200 ${
        mobileOpen ? "translate-x-0" : "-translate-x-full"
      } w-64 ${compact ? "md:w-[76px]" : "md:w-64"} md:static md:translate-x-0`}
    >
      <div className={`flex h-[68px] shrink-0 items-center gap-3 px-4 ${compact ? "justify-center" : ""}`}>
        <div className="grid h-9 w-9 shrink-0 place-items-center rounded-xl bg-[#6D5EF6] text-white">✦</div>
        {!compact && (
          <div className="min-w-0 flex-1">
            <b className="block truncate text-sm">PeoplePulse</b>
            <div className="truncate text-[10px] font-semibold tracking-widest text-white/50">PEOPLE · TALENT · DELIVERY</div>
          </div>
        )}
        {!compact && (
          <button className="rounded-lg p-1 text-white/70 hover:bg-white/10 md:hidden" onClick={onCloseMobile} aria-label="Close menu">
            ✕
          </button>
        )}
      </div>

      <nav className="sidebar-scroll min-h-0 flex-1 overflow-y-auto overflow-x-hidden px-2 pb-2" aria-label="Primary">
        {groups.map(([group, links]) => {
          const expanded = compact || !closedGroups.includes(group);
          return (
            <div key={group} className="mb-1">
              {!compact && (
                <button
                  type="button"
                  onClick={() => toggleGroup(group)}
                  aria-expanded={expanded}
                  className="mb-1 mt-3 flex w-full items-center gap-2 rounded-lg px-2 py-1.5 text-left text-[11px] font-bold uppercase tracking-widest text-white/45 hover:bg-white/5 hover:text-white"
                >
                  <GroupIcon name={group} />
                  <span className="flex-1 truncate">{group}</span>
                  <ChevronDown className={`h-3.5 w-3.5 shrink-0 transition ${expanded ? "rotate-0" : "-rotate-90"}`} aria-hidden="true" />
                </button>
              )}
              {compact && <div className="my-2 border-t border-white/10" />}
              {expanded &&
                links.map((link) => {
                  const isActive = isNavActive(location.pathname, link.path, navPaths);
                  return (
                    <NavLink
                      key={link.path}
                      to={link.path}
                      end={link.path === "/" || navPaths.some((path) => path !== link.path && path.startsWith(`${link.path}/`))}
                      title={compact ? link.label : undefined}
                      onClick={onCloseMobile}
                      aria-current={isActive ? "page" : undefined}
                      className={`flex items-center rounded-xl text-sm transition ${
                        compact ? "justify-center px-0 py-2.5" : "gap-2.5 px-3 py-2"
                      } ${isActive ? "bg-[#6D5EF6] font-semibold text-white shadow-[0_8px_20px_rgba(109,94,246,.35)]" : "text-white/75 hover:bg-white/10 hover:text-white"}`}
                    >
                      <Icon name={link.icon} />
                      {!compact && <span className="truncate">{link.label}</span>}
                      {compact && <span className="sr-only">{link.label}</span>}
                    </NavLink>
                  );
                })}
            </div>
          );
        })}
      </nav>

      <div className="mt-auto border-t border-white/10 p-3">
        {!compact && user ? (
          <div className="mb-2 flex items-center gap-3 rounded-xl bg-white/5 px-2 py-2">
            <span className="grid h-9 w-9 place-items-center rounded-full bg-[#6D5EF6] text-xs font-bold">{initials(user.name)}</span>
            <div className="min-w-0">
              <b className="block truncate text-sm">{user.name}</b>
              <div className="truncate text-[11px] capitalize text-white/50">{user.roles[0]?.replaceAll("_", " ")}</div>
            </div>
          </div>
        ) : null}
        <button
          type="button"
          onClick={() => setCollapsed((value) => !value)}
          className="hidden w-full items-center justify-center gap-2 rounded-xl px-3 py-2 text-sm text-white/70 hover:bg-white/10 md:flex"
          aria-pressed={collapsed}
          aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
        >
          {collapsed ? <ChevronRight className="h-4 w-4" /> : <ChevronLeft className="h-4 w-4" />}
          {!compact && <span>Collapse</span>}
        </button>
      </div>
    </aside>
  );
}

export const SIDEBAR_ICON_KEYS = Object.keys(ITEM_ICONS);
