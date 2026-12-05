"use client";
import { useState } from "react";
import { useRouter } from "next/navigation";
import { api, setSession } from "@/lib/api";
import Logo from "@/components/Logo";

export default function LoginPage() {
  const router = useRouter();
  const [mode, setMode] = useState<"login" | "signup">("login");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      const r = await api<{ token: string; onboarded: boolean }>(`/auth/${mode}`, {
        method: "POST",
        body: JSON.stringify({ email, password }),
      });
      setSession(r.token, email);
      router.replace(r.onboarded ? "/dashboard" : "/survey");
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="flex min-h-screen items-center justify-center gap-16 p-6">
      <div className="hidden text-[160px] lg:block" aria-hidden>🧑‍🌾</div>
      <form onSubmit={submit} className="screen w-full max-w-sm p-8">
        <div className="mb-4 text-center text-3xl"><Logo /></div>
        <h1 className="text-center text-2xl font-bold">{mode === "login" ? "Welcome Back" : "Join GreenQuest"}</h1>
        <p className="mb-6 text-center text-sm text-gray-500">
          {mode === "login" ? "Sign in to continue your eco journey" : "Start growing your plant today"}
        </p>
        <label className="mb-1 block text-sm font-semibold" htmlFor="email">Email</label>
        <input id="email" type="email" required className="input mb-4" value={email} onChange={(e) => setEmail(e.target.value)} />
        <label className="mb-1 block text-sm font-semibold" htmlFor="pw">Password</label>
        <input id="pw" type="password" required minLength={6} className="input mb-4" value={password} onChange={(e) => setPassword(e.target.value)} />
        {error && <p className="mb-3 text-sm text-red-600" role="alert">{error}</p>}
        <button className="btn w-full" disabled={busy}>{busy ? "..." : mode === "login" ? "Sign In" : "Create Account"}</button>
        <p className="mt-4 text-center text-sm text-gray-500">
          {mode === "login" ? "Don't have an account? " : "Already have an account? "}
          <button type="button" className="font-semibold text-leaf-600 underline" onClick={() => setMode(mode === "login" ? "signup" : "login")}>
            {mode === "login" ? "Sign up" : "Sign in"}
          </button>
        </p>
      </form>
      <div className="hidden text-[160px] lg:block" aria-hidden>🌱</div>
    </main>
  );
}
