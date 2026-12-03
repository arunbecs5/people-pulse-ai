import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { useForm } from "react-hook-form";
import { z } from "zod";
import { zodResolver } from "@hookform/resolvers/zod";
import { api, ApiError } from "../lib/api";
import { DEMO_ACCOUNTS, DEMO_PASSWORD } from "../lib/demo";
import { type SessionUser } from "../lib/rbac";
import { useSession } from "../stores/session";
import { Button, ErrorNote, Field, inputClass } from "../components/ui";

const loginSchema = z.object({
  email: z.string().email(),
  password: z.string().min(10),
});

export function Login() {
  const setSession = useSession((state) => state.setSession);
  const navigate = useNavigate();
  const form = useForm<z.infer<typeof loginSchema>>({ resolver: zodResolver(loginSchema), defaultValues: { email: "admin@peoplepulse.local", password: DEMO_PASSWORD } });
  const [error, setError] = useState("");
  async function onSubmit(values: z.infer<typeof loginSchema>) {
    setError("");
    try {
      const payload = await api<{ access_token: string; user: SessionUser }>("/api/v1/auth/login", { method: "POST", body: JSON.stringify(values) });
      setSession(payload.access_token, payload.user);
      navigate("/");
    } catch (reason) {
      setError(reason instanceof ApiError ? reason.message : "Sign-in failed");
    }
  }
  return (
    <div className="hire-page grid min-h-screen place-items-center p-6">
      <form onSubmit={form.handleSubmit(onSubmit)} className="w-full max-w-xl rounded-2xl border border-line bg-white p-8 shadow-card">
        <div className="mb-6 flex items-center gap-3">
          <div className="grid h-11 w-11 place-items-center rounded-xl bg-gradient-to-br from-primary to-[#9A91FF] text-white">✦</div>
          <div><b className="text-lg">PeoplePulse</b><div className="text-xs font-semibold tracking-widest text-muted">PEOPLE · TALENT · DELIVERY</div></div>
        </div>
        <h1 className="text-2xl font-extrabold">Sign in</h1>
        <p className="mt-2 text-[15px] text-muted">Local demo accounts share the password <b>{DEMO_PASSWORD}</b>. Navigation is filtered by role.</p>
        <div className="mt-5 space-y-3">
          <Field label="Work email"><input className={inputClass} {...form.register("email")} /></Field>
          <Field label="Password"><input type="password" className={inputClass} {...form.register("password")} /></Field>
          {form.formState.errors.password && <ErrorNote message="Password must be at least 10 characters." />}
          {error && <ErrorNote message={error} />}
          <Button type="submit">Sign in</Button>
        </div>
        <div className="mt-6">
          <div className="text-xs font-bold uppercase tracking-widest text-muted">Demo logins</div>
          <div className="mt-3 grid gap-2 md:grid-cols-2">
            {DEMO_ACCOUNTS.map((account) => (
              <button
                key={account.email}
                type="button"
                className="rounded-xl border border-line bg-white/80 p-3 text-left text-sm hover:border-primary hover:bg-soft dark:border-[#344052] dark:bg-[#151b2c]"
                onClick={() => form.reset({ email: account.email, password: DEMO_PASSWORD })}
              >
                <b>{account.name}</b>
                <div className="text-primary">{account.role}</div>
                <div className="mt-1 text-muted">{account.email}</div>
              </button>
            ))}
          </div>
        </div>
      </form>
    </div>
  );
}
