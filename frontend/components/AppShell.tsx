"use client";
import { createContext, useCallback, useContext, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { api, setSession, token, type Stats } from "@/lib/api";
import Logo from "@/components/Logo";

const StatsCtx = createContext<{ stats: Stats | null; refresh: () => Promise<void> }>({ stats: null, refresh: async () => {} });
export const useStats = () => useContext(StatsCtx);

const NAV = [
  ["/dashboard", "Dashboard"],
  ["/missions", "Missions"],
  ["/receipts", "Receipt Scanner"],
  ["/shopping", "Shopping Assistant"],
  ["/impact", "Future Impact"],
  ["/friends", "Friends"],
  ["/leaderboard", "Leaderboard"],
  ["/profile", "Profile"],
];

export default function AppShell({ children }: { children: React.ReactNode }) {
  const router = useRouter();
  const path = usePathname();
  const [stats, setStats] = useState<Stats | null>(null);
  const [open, setOpen] = useState(true);
  const pageRef = useRef<HTMLDivElement>(null);

  // Replay a short enter animation on each tab change, without remounting the page.
  useEffect(() => {
    if (matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    pageRef.current?.animate(
      [
        { opacity: 0, transform: "translateY(12px)" },
        { opacity: 1, transform: "none" },
      ],
      { duration: 280, easing: "cubic-bezier(0.22, 1, 0.36, 1)" },
    );
  }, [path]);

  const refresh = useCallback(async () => setStats(await api<Stats>("/me/stats")), []);
  useEffect(() => {
    if (!token()) router.replace("/login");
    else api<Stats>("/me/stats").then(setStats).catch(() => {});
  }, [router]);

  return (
    <StatsCtx.Provider value={{ stats, refresh }}>
      <div className="flex min-h-screen">
        <aside className="sticky top-0 flex h-screen w-52 shrink-0 flex-col p-3 text-navy-900">
          <Link href="/dashboard" className="px-2 py-3 text-2xl"><Logo /></Link>
          <nav className="mt-2 flex flex-col gap-1">
            {NAV.map(([href, label]) => (
              <Link key={href} href={href} className={`rounded-full px-4 py-2 text-sm font-semibold transition-colors duration-200 ${path === href ? "bg-navy-800 text-white" : "hover:bg-white/30"}`}>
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
              className="btn mt-4 w-full py-2 text-sm"
              onClick={() => {
                setSession(null);
                router.replace("/login");
              }}
            >
              Logout
            </button>
          </div>
        </aside>
        <div className="min-w-0 flex-1 p-3 pl-0">
          <div className="screen min-h-[calc(100vh-24px)] overflow-hidden">
            <div ref={pageRef}>{children}</div>
          </div>
        </div>
      </div>
    </StatsCtx.Provider>
  );
}

function Mini({ icon, value, label }: { icon: string; value: string; label: string }) {
  return (
    <div className="flex flex-col items-center">
      <div className="badge h-9 w-9 text-base">{icon}</div>
      <div className="mt-1 font-bold">{value}</div>
      <div className="text-[10px] opacity-70">{label}</div>
    </div>
  );
}
