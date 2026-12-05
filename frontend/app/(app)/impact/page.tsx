"use client";
import { useEffect, useState } from "react";
import Link from "next/link";
import { api, type Stats } from "@/lib/api";
import Plant from "@/components/Plant";

type Impact = {
  stats: Stats;
  breakdown: Record<string, { co2_kg: number; percentage: number; actions: { text: string; co2_kg: number; count: number }[] }>;
  projections: { month: number; six_months: number; year: number };
  best_case_year: number;
  timeline: { month: number; current: number; best: number }[];
};

const COLORS: Record<string, string> = { energy: "#ffb547", food: "#33c08d", shopping: "#ff4f8b", transportation: "#23246b" };

export default function ImpactPage() {
  const [data, setData] = useState<Impact | null>(null);
  const [tab, setTab] = useState("food");
  useEffect(() => {
    api<Impact>("/impact").then(setData).catch(() => {});
  }, []);
  if (!data) return <main className="p-6">Loading...</main>;
  const { stats, breakdown, projections } = data;

  return (
    <div className="flex min-h-screen">
      <main className="mx-auto w-full max-w-3xl flex-1 p-6">
        <h1 className="text-3xl font-bold">Future Impact</h1>
        <p className="text-sm text-gray-500">Visualize your long-term environmental contribution</p>
        <div className="mt-6 grid gap-4 md:grid-cols-2">
          <section className="card p-5">
            <h2 className="font-bold">Impact Breakdown</h2>
            <div className="flex items-center gap-4">
              <Donut breakdown={breakdown} total={stats.co2_saved_kg} />
              <ul className="text-xs">
                {Object.keys(COLORS).map((c) => (
                  <li key={c} className="flex items-center gap-1.5 capitalize">
                    <span className="h-2.5 w-2.5 rounded-full" style={{ background: COLORS[c] }} /> {c} <b>{breakdown[c].percentage}%</b>
                  </li>
                ))}
              </ul>
            </div>
            <div className="mt-3 flex flex-wrap gap-1" role="tablist">
              {Object.keys(COLORS).map((c) => (
                <button key={c} role="tab" aria-selected={tab === c} onClick={() => setTab(c)} className={`rounded-full px-2.5 py-1 text-xs capitalize ${tab === c ? "bg-navy-700 text-white" : "bg-mist-100"}`}>{c}</button>
              ))}
            </div>
            <ul className="mt-3 max-h-32 overflow-auto text-sm">
              {breakdown[tab].actions.length === 0 && <li className="text-gray-400">No {tab} actions yet.</li>}
              {breakdown[tab].actions.map((a, i) => (
                <li key={i} className="flex justify-between border-b border-mist-100 py-1">
                  <span className="truncate pr-2">{a.text}{a.count > 1 ? ` ×${a.count}` : ""}</span><span className="shrink-0 font-semibold">{a.co2_kg}kg</span>
                </li>
              ))}
            </ul>
          </section>
          <ShareCard stats={stats} yearKg={projections.year} />
        </div>
        <div className="mt-4 grid grid-cols-3 gap-4">
          <Projection label="1 Month Projection" kg={projections.month} />
          <Projection label="6 Month Projection" kg={projections.six_months} />
          <Projection label="1 Year Projection" kg={projections.year} />
        </div>
        <section className="card mt-4 p-5">
          <h2 className="font-bold">Projected Impact Timeline</h2>
          <div className="mt-1 flex justify-center gap-4 text-xs">
            <span className="text-lime-600">━ Best Case Scenario</span>
            <span className="text-navy-700">━ Your Current Pace</span>
          </div>
          <LineChart points={data.timeline} />
          <div className="mt-3 flex items-center justify-between gap-3 rounded-lg bg-leaf-100 p-3 text-sm">
            <p>
              <b>Bridge the Gap!</b> If you complete your suggested missions, you could save an extra{" "}
              <span className="pill">{Math.max(0, Math.round(data.best_case_year - projections.year))} kg</span> of CO2 this year.
            </p>
            <Link href="/missions" className="btn shrink-0 text-sm">View Missions</Link>
          </div>
        </section>
      </main>
      <aside className="hidden w-64 shrink-0 flex-col gap-4 p-5 xl:flex">
        {[["🌳", "Nature & You", "Every action counts towards a greener future."], ["🤝", "Join the Movement", "Protecting our planet, one step at a time."], ["🌎", "Global Impact", "Make a difference for the whole world."]].map(([e, t, s]) => (
          <div key={t} className="card p-5 text-center">
            <div className="text-6xl" aria-hidden>{e}</div>
            <p className="mt-2 font-bold">{t}</p>
            <p className="text-xs text-gray-500">{s}</p>
          </div>
        ))}
      </aside>
    </div>
  );
}

function Projection({ label, kg }: { label: string; kg: number }) {
  return (
    <div className="card p-4 text-center">
      <p className="text-[11px] font-semibold uppercase text-gray-500">{label}</p>
      <p className="text-2xl font-bold">{kg}kg CO2</p>
      <p className="text-[11px] text-gray-400">≈ {Math.round(kg / 0.404)} miles not driven</p>
    </div>
  );
}

function Donut({ breakdown, total }: { breakdown: Impact["breakdown"]; total: number }) {
  const sum = Object.values(breakdown).reduce((s, b) => s + b.co2_kg, 0);
  const r = 50, c = 2 * Math.PI * r;
  let offset = 0;
  return (
    <svg viewBox="0 0 140 140" width="150" height="150" role="img" aria-label={`CO2 saved ${total} kg`}>
      <circle cx="70" cy="70" r={r} fill="none" stroke="#eef2f7" strokeWidth="18" />
      {sum > 0 && Object.entries(breakdown).map(([k, b]) => {
        const len = (b.co2_kg / sum) * c;
        const el = <circle key={k} cx="70" cy="70" r={r} fill="none" stroke={COLORS[k]} strokeWidth="18" strokeDasharray={`${len} ${c - len}`} strokeDashoffset={-offset} transform="rotate(-90 70 70)" />;
        offset += len;
        return el;
      })}
      <text x="70" y="66" textAnchor="middle" fontSize="10" fill="#666">CO2 Saved</text>
      <text x="70" y="82" textAnchor="middle" fontSize="15" fontWeight="bold">{total}kg</text>
    </svg>
  );
}

function LineChart({ points }: { points: Impact["timeline"] }) {
  const W = 560, H = 200, P = 34;
  const max = Math.max(1, ...points.map((p) => p.best));
  const x = (m: number) => P + (m / 12) * (W - 2 * P);
  const y = (v: number) => H - P - (v / max) * (H - 2 * P);
  const path = (k: "current" | "best") => points.map((p, i) => `${i ? "L" : "M"}${x(p.month)},${y(p[k])}`).join(" ");
  return (
    <svg viewBox={`0 0 ${W} ${H}`} className="mt-2 w-full" role="img" aria-label="Projected CO2 savings over 12 months">
      {[0, 0.5, 1].map((t) => (
        <g key={t}>
          <line x1={P} x2={W - P} y1={y(max * t)} y2={y(max * t)} stroke="#eef2f7" />
          <text x={P - 6} y={y(max * t) + 3} textAnchor="end" fontSize="9" fill="#888">{Math.round(max * t)}</text>
        </g>
      ))}
      <path d={path("best")} fill="none" stroke="#33c08d" strokeWidth="2.5" strokeDasharray="6 4" />
      <path d={path("current")} fill="none" stroke="#23246b" strokeWidth="2.5" />
      {[0, 6, 12].map((m) => <text key={m} x={x(m)} y={H - 12} textAnchor="middle" fontSize="9" fill="#888">{m === 0 ? "Now" : `${m} Months`}</text>)}
    </svg>
  );
}

function ShareCard({ stats, yearKg }: { stats: Stats; yearKg: number }) {
  function download() {
    const cv = document.createElement("canvas");
    cv.width = 600;
    cv.height = 600;
    const g = cv.getContext("2d")!;
    g.fillStyle = "#33c08d";
    g.fillRect(0, 0, 600, 600);
    g.fillStyle = "#fff";
    g.textAlign = "center";
    g.font = "bold 22px sans-serif";
    g.fillText("MY ECO IMPACT", 300, 70);
    g.font = "120px sans-serif";
    g.fillText(stats.plant.stage <= 2 ? "🌱" : "🌳", 300, 240);
    g.font = "26px sans-serif";
    g.fillText("I'm on track to save", 300, 320);
    g.font = "bold 72px sans-serif";
    g.fillText(`${Math.round(yearKg)}kg`, 300, 400);
    g.font = "22px sans-serif";
    g.fillText("of CO2 this year!", 300, 440);
    g.fillText(`Level ${stats.level}  ·  ${stats.total_xp} XP  ·  ${stats.missions_completed} missions`, 300, 520);
    g.font = "16px sans-serif";
    g.fillText("GreenQuest", 300, 570);
    const a = Object.assign(document.createElement("a"), { href: cv.toDataURL("image/png"), download: `my-eco-impact-${new Date().toISOString().slice(0, 10)}.png` });
    a.click();
  }
  return (
    <section className="relative flex flex-col items-center rounded-2xl bg-navy-700 p-5 text-white">
      <button aria-label="Download share card" onClick={download} className="absolute right-3 top-3 rounded-full bg-white/15 p-2 hover:bg-white/25">⤴</button>
      <span className="rounded-full bg-white/15 px-3 py-1 text-[10px] font-bold tracking-wider">MY ECO IMPACT</span>
      <div className="my-2 rounded-full bg-white/10"><Plant stage={stats.plant.stage} size={90} /></div>
      <p className="text-sm">I&apos;m on track to save</p>
      <p className="text-4xl font-extrabold">{Math.round(yearKg)}kg</p>
      <p className="text-xs opacity-80">of CO2 this year!</p>
      <div className="mt-3 grid w-full grid-cols-3 rounded-lg bg-white/10 py-2 text-center text-xs">
        <div><b className="block text-base">{stats.level}</b>Level</div>
        <div><b className="block text-base">{stats.total_xp}</b>XP</div>
        <div><b className="block text-base">{stats.equivalents.led_hours}</b>LED hrs</div>
      </div>
    </section>
  );
}
