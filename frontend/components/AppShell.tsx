"use client";
import { createContext, useCallback, useContext, useEffect, useState } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { api, setSession, token, type Stats } from "@/lib/api";

const StatsCtx = createContext<{ stats: Stats | null; refresh: () => Promise<void> }>({ stats: null, refresh: async () => {} });
export const useStats = () => useContext(StatsCtx);

const NAV = [
  ["/dashboard", "Dashboard"],
  ["/missions", "Missions"],
  ["/receipts", "Receipt Scanner"],
  ["/shopping", "Shopping Assistant"],
  ["/impact", "Future Impact"],
  ["/profile", "Profile"],
];

export default function AppShell({ children }: { children: React.ReactNode }) {
  const router = useRouter();
  const path = usePathname();
  const [stats, setStats] = useState<Stats | null>(null);
  const [open, setOpen] = useState(true);

  const refresh = useCallback(async () => setStats(await api<Stats>("/me/stats")), []);
  useEffect(() => {
    if (!token()) router.replace("/login");
    else api<Stats>("/me/stats").then(setStats).catch(() => {});
  }, [router]);

  return (
    <StatsCtx.Provider value={{ stats, refresh }}>
      <div className="flex min-h-screen">
        <aside className="sticky top-0 flex h-screen w-48 shrink-0 flex-col bg-forest-900 p-3 text-white">
          <Link href="/dashboard" className="px-2 py-3 text-xl font-extrabold">EcoQuest</Link>
          <nav className="mt-2 flex flex-col gap-1">
            {NAV.map(([href, label]) => (
              <Link key={href} href={href} className={`rounded-lg px-3 py-2 text-sm font-semibold ${path === href ? "bg-forest-700" : "hover:bg-forest-800"}`}>
                {label}
              </Link>
            ))}
          </nav>
          <div className="mt-auto">
            <button className="flex w-full items-center justify-between px-2 text-xs font-semibold" onClick={() => setOpen(!open)} aria-expanded={open}>
              Total Impact <span>{open ? "▾" : "▸"}</span>
            </button>
            {open && (
              <div className="mt-2 grid grid-cols-3 gap-1 text-center text-xs">
                <Mini icon="🌍" value={`${stats?.co2_saved_kg ?? 0}kg`} label="CO2" />
                <Mini icon="⚡" value={`${stats?.total_xp ?? 0}`} label="XP" />
                <Mini icon="🔥" value={`${stats?.current_streak ?? 0}`} label="Days" />
              </div>
            )}
            <button
              className="mt-4 w-full rounded-lg bg-forest-800 py-2 text-sm font-semibold hover:bg-forest-700"
              onClick={() => {
                setSession(null);
                router.replace("/login");
              }}
            >
              Logout
            </button>
          </div>
        </aside>
        <div className="min-w-0 flex-1">{children}</div>
      </div>
    </StatsCtx.Provider>
  );
}

function Mini({ icon, value, label }: { icon: string; value: string; label: string }) {
  return (
    <div>
      <div>{icon}</div>
      <div className="font-bold">{value}</div>
      <div className="text-[10px] opacity-70">{label}</div>
    </div>
  );
}
