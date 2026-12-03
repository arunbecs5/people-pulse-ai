import { ReactNode, useEffect, useState } from "react";
import { Navigate, Outlet } from "react-router-dom";
import { api } from "../lib/api";
import { type SessionUser } from "../lib/rbac";
import { useSession } from "../stores/session";
import { AppShell } from "./app-shell";

export function AuthGuard({ children }: { children?: ReactNode }) {
  const token = useSession((state) => state.accessToken);
  const setSession = useSession((state) => state.setSession);
  const [ready, setReady] = useState(Boolean(token));
  useEffect(() => {
    if (token) return;
    api<{ access_token: string; user: SessionUser }>("/api/v1/auth/refresh", { method: "POST" })
      .then((payload) => setSession(payload.access_token, payload.user))
      .catch(() => undefined)
      .finally(() => setReady(true));
  }, [token, setSession]);
  if (!ready) return <div className="grid min-h-screen place-items-center text-sm">Checking session…</div>;
  if (!useSession.getState().accessToken) return <Navigate to="/login" replace />;
  return <AppShell>{children ?? <Outlet />}</AppShell>;
}
