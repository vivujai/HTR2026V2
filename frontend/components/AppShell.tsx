"use client";
import { createContext, useCallback, useContext, useEffect, useLayoutEffect, useRef, useState } from "react";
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

  const navRef = useRef<HTMLElement>(null);
  const scanRef = useRef<HTMLDivElement>(null);
  const [pill, setPill] = useState<{ top: number; height: number } | null>(null);

  // Slide the active-tab pill to whichever link matches the current route.
  useLayoutEffect(() => {
    const el = navRef.current?.querySelector<HTMLElement>(`a[href="${path}"]`);
    setPill(el ? { top: el.offsetTop, height: el.offsetHeight } : null);
  }, [path]);

  // On each tab change: fade the page in, stagger its cards, sweep a scan line. No remount.
  useEffect(() => {
    if (matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    const ease = "cubic-bezier(0.22, 1, 0.36, 1)";
    pageRef.current?.animate(
      [
        { opacity: 0, transform: "translateY(12px)" },
        { opacity: 1, transform: "none" },
      ],
      { duration: 280, easing: ease },
    );
    pageRef.current?.querySelectorAll(".card").forEach((card, i) =>
      // Single keyframe: animates from here to the card's own styles (keeps e.g. opacity-70).
      card.animate([{ opacity: 0, transform: "translateY(16px) scale(0.98)" }], {
        duration: 420,
        delay: 60 + Math.min(i, 10) * 45,
        easing: ease,
        fill: "backwards",
      }),
    );
    scanRef.current?.animate(
      [
        { opacity: 1, transform: "translateX(-100%)" },
        { opacity: 1, transform: "translateX(100%)" },
      ],
      { duration: 650, easing: ease },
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
          <nav ref={navRef} className="relative mt-2 flex flex-col gap-1">
            {pill && (
              <span
                aria-hidden
                className="absolute inset-x-0 top-0 rounded-full bg-navy-800 shadow-[0_6px_18px_rgba(20,21,66,0.35),0_0_0_2px_rgba(79,211,161,0.35)] transition-[transform,height] duration-300 ease-[cubic-bezier(0.22,1,0.36,1)] motion-reduce:transition-none"
                style={{ transform: `translateY(${pill.top}px)`, height: pill.height }}
              />
            )}
            {NAV.map(([href, label]) => (
              <Link key={href} href={href} className={`relative rounded-full px-4 py-2 text-sm font-semibold transition-all duration-200 ${path === href ? `text-white ${pill ? "" : "bg-navy-800"}` : "hover:translate-x-1 hover:bg-white/30"}`}>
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
                <Mini icon="🌍" value={stats?.co2_saved_kg ?? 0} suffix="kg" label="CO2" />
                <Mini icon="⚡" value={stats?.total_xp ?? 0} label="XP" />
                <Mini icon="🔥" value={stats?.current_streak ?? 0} label="Days" />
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
          <div className="screen relative min-h-[calc(100vh-24px)] overflow-hidden">
            <div ref={scanRef} className="scanline" aria-hidden />
            <div ref={pageRef}>{children}</div>
          </div>
        </div>
      </div>
    </StatsCtx.Provider>
  );
}

// Counts a number up from its previous value, like a readout ticking over.
function useCountUp(target: number) {
  const [shown, setShown] = useState(target);
  const from = useRef(target);
  useEffect(() => {
    const start = from.current;
    from.current = target;
    if (start === target || matchMedia("(prefers-reduced-motion: reduce)").matches) return setShown(target);
    const t0 = performance.now();
    let raf = 0;
    const tick = (t: number) => {
      const k = Math.min((t - t0) / 900, 1);
      setShown(start + (target - start) * (1 - (1 - k) ** 3));
      if (k < 1) raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, [target]);
  // Keep the target's decimal places so e.g. 12.5kg doesn't flash as 12.4837kg.
  const decimals = (String(target).split(".")[1] ?? "").length;
  return shown.toFixed(decimals);
}

function Mini({ icon, value, suffix = "", label }: { icon: string; value: number; suffix?: string; label: string }) {
  const shown = useCountUp(value);
  return (
    <div className="flex flex-col items-center">
      <div className="badge h-9 w-9 text-base">{icon}</div>
      <div className="mt-1 font-bold tabular-nums">{shown}{suffix}</div>
      <div className="text-[10px] opacity-70">{label}</div>
    </div>
  );
}
