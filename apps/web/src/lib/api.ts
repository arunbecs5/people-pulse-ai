import { useSession } from "../stores/session";

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

export async function api<T>(path: string, init: RequestInit = {}, retry = true): Promise<T> {
  const headers = new Headers(init.headers);
  headers.set("X-PeoplePulse-Request", "1");
  const token = useSession.getState().accessToken;
  if (token) headers.set("Authorization", `Bearer ${token}`);
  if (init.body && !(init.body instanceof FormData) && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  const response = await fetch(path, { ...init, headers, credentials: "include" });
  if (response.status === 401 && retry && !path.endsWith("/auth/login")) {
    const refreshed = await fetch("/api/v1/auth/refresh", {
      method: "POST",
      credentials: "include",
      headers: { "X-PeoplePulse-Request": "1" },
    });
    if (refreshed.ok) {
      const payload = await refreshed.json();
      useSession.getState().setSession(payload.access_token, payload.user);
      return api<T>(path, init, false);
    }
    useSession.getState().clear();
  }
  if (!response.ok) {
    let message = response.statusText;
    try {
      const body = await response.json();
      message = body.error?.message || message;
    } catch {
      message = response.statusText;
    }
    throw new ApiError(response.status, message);
  }
  if (response.status === 204) return undefined as T;
  const type = response.headers.get("content-type") || "";
  if (!type.includes("application/json")) return (await response.blob()) as T;
  return response.json();
}
