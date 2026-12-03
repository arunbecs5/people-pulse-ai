import { ReactNode, useState } from "react";
import { Bell, Menu, Moon, Search, Sun } from "lucide-react";
import { api } from "../lib/api";
import { visibleNav } from "../lib/rbac";
import { useSession } from "../stores/session";
import { Sidebar } from "./sidebar";

export function AppShell({ children }: { children: ReactNode }) {
  const user = useSession((state) => state.user);
  const theme = useSession((state) => state.theme);
  const setTheme = useSession((state) => state.setTheme);
  const clear = useSession((state) => state.clear);
  const items = visibleNav(user);
  const [open, setOpen] = useState(false);
  const [toast, setToast] = useState("");
  return (
    <div className="flex h-screen overflow-hidden bg-canvas text-ink dark:bg-[#0b1020] dark:text-slate-100">
      <Sidebar items={items} mobileOpen={open} onCloseMobile={() => setOpen(false)} />
      {open && <button className="fixed inset-0 z-30 bg-black/30 md:hidden" onClick={() => setOpen(false)} aria-label="Close menu" />}
      <main className="flex min-w-0 flex-1 flex-col">
        <header className="topbar-gradient flex h-[68px] items-center gap-3 px-4 text-ink md:px-7">
          <button className="rounded-lg p-1 text-ink md:hidden" onClick={() => setOpen(true)} aria-label="Open menu">
            <Menu className="h-5 w-5" />
          </button>
          <div className="hidden min-w-0 md:block">
            <div className="text-[11px] font-semibold uppercase tracking-widest text-muted">PeoplePulse</div>
            <div className="truncate text-sm font-bold capitalize">{user?.roles[0]?.replaceAll("_", " ")}</div>
          </div>
          <label className="relative ml-2 hidden max-w-md flex-1 md:block">
            <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-muted" />
            <input className="w-full rounded-xl border border-line bg-white/80 py-2 pl-9 pr-3 text-sm outline-none focus:border-primary" placeholder="Search people, jobs, interviews" readOnly />
          </label>
          <div className="ml-auto flex items-center gap-3 text-sm">
            <button onClick={() => setTheme(theme === "dark" ? "light" : "dark")} aria-label="Toggle theme" className="rounded-lg p-2 hover:bg-white/70">
              {theme === "dark" ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
            </button>
            <button className="rounded-lg p-2 hover:bg-white/70" onClick={async () => { const notes = await api<Array<{ title: string }>>("/api/v1/notifications"); setToast(notes[0]?.title || "No notifications"); }} aria-label="Notifications">
              <Bell className="h-4 w-4" />
            </button>
            <span className="grid h-9 w-9 place-items-center rounded-full bg-primary text-xs font-bold text-white">{user?.name.slice(0, 2).toUpperCase()}</span>
            <span className="hidden sm:block">{user?.name}</span>
            <button className="text-sm font-semibold text-primary" onClick={async () => { try { await api("/api/v1/auth/logout", { method: "POST" }); } finally { clear(); } }}>Sign out</button>
          </div>
        </header>
        <div className="hire-page flex-1 overflow-y-auto p-4 md:p-7"><div className="mx-auto max-w-[1500px]">{children}</div></div>
      </main>
      {toast && <div className="glass fixed bottom-5 right-5 z-50 rounded-xl px-4 py-3 text-sm">{toast}</div>}
    </div>
  );
}
