import { create } from "zustand";
import type { SessionUser } from "../lib/rbac";

type SessionState = {
  accessToken: string | null;
  user: SessionUser | null;
  theme: "light" | "dark";
  setSession: (accessToken: string, user: SessionUser) => void;
  setTheme: (theme: "light" | "dark") => void;
  clear: () => void;
};

function readTheme(): "light" | "dark" {
  try {
    const value = globalThis.localStorage?.getItem?.("pp-theme");
    return value === "dark" ? "dark" : "light";
  } catch {
    return "light";
  }
}

export const useSession = create<SessionState>((set) => ({
  accessToken: null,
  user: null,
  theme: readTheme(),
  setSession: (accessToken, user) => set({ accessToken, user }),
  setTheme: (theme) => {
    try {
      globalThis.localStorage?.setItem?.("pp-theme", theme);
    } catch {
      /* ignore */
    }
    if (typeof document !== "undefined") {
      document.documentElement.classList.toggle("dark", theme === "dark");
    }
    set({ theme });
  },
  clear: () => set({ accessToken: null, user: null }),
}));
