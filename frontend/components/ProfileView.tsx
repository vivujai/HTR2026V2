"use client";
import { useEffect, useState } from "react";
import Link from "next/link";
import { api, type Stats } from "@/lib/api";

export type Profile = { id: string; email: string; name: string; stats: Stats; tier: string | null; footprint: Record<string, number> | null };

/** Profile page body. `path` is /profile for you, /friends/{id}/profile for a friend (read-only). */
export default function ProfileView({ path, own }: { path: string; own: boolean }) {
  const [p, setP] = useState<Profile | null>(null);
  const [error, setError] = useState("");
  const [name, setName] = useState("");
  const [saved, setSaved] = useState(false);
  useEffect(() => {
    api<Profile>(path).then((r) => { setP(r); setName(r.name); }).catch((e) => setError(e.message));
  }, [path]);
  if (error) return <main className="p-6">{error}. <Link href="/friends" className="font-semibold text-navy-700">Back to Friends</Link></main>;
  if (!p) return <main className="p-6">Loading...</main>;
  const s = p.stats;

  async function saveName(e: React.FormEvent) {
    e.preventDefault();
    const r = await api<Profile>("/profile", { method: "PATCH", body: JSON.stringify({ name }) });
    setP(r);
    setSaved(true);
  }

  return (
    <main className="mx-auto max-w-4xl p-6">
      {!own && <Link href="/friends" className="text-sm font-semibold text-navy-700">← Friends</Link>}
      <h1 className="text-3xl font-bold">{own ? "Profile" : p.name}</h1>
      <div className="mt-6 grid grid-cols-2 gap-4 md:grid-cols-4">
        <Tile value={`${s.total_xp}`} label="Total XP" sub="Experience Points" />
        <Tile value={`Level ${s.level}`} label="Current Level" sub={`${Math.round(s.level_progress * 100)}% to next`} />
        <Tile value={`${s.co2_saved_kg}kg`} label="CO2 Saved" sub="Carbon Reduced" />
        <Tile value={`$${s.money_saved.toFixed(2)}`} label="Money Saved" sub="Total Savings" />
      </div>
      <h2 className="mt-8 text-xl font-bold">{own ? "Your" : `${p.name}'s`} Environmental Impact</h2>
      <section className="card mt-3 p-5">
        <p className="text-sm text-gray-500">{own ? "Your" : "Their"} efforts are equivalent to:</p>
        <div className="mt-3 grid grid-cols-3 gap-4 text-center">
          <Eq icon="🌳" value={s.equivalents.trees_planted} label="Trees Planted" />
          <Eq icon="🚗" value={s.equivalents.miles_not_driven} label="Miles Not Driven" />
          <Eq icon="💡" value={s.equivalents.led_hours.toLocaleString()} label="Hours of LED Lights" />
        </div>
      </section>
      <div className="mt-4 grid gap-4 md:grid-cols-2">
        <section className="card p-5">
          <h3 className="font-bold">🎯 Mission Progress</h3>
          <p className="mt-2 text-4xl font-bold text-navy-700">{s.missions_completed}</p>
          <p className="text-sm text-gray-500">Missions Completed</p>
          {own && <Link href="/missions" className="mt-2 inline-block text-sm font-semibold text-navy-700">View All Missions →</Link>}
        </section>
        <section className="card p-5">
          <h3 className="font-bold">🔥 Consistency</h3>
          <p className="mt-2 text-xs text-gray-500">Current Streak</p>
          <p className="text-3xl font-bold text-navy-700">{s.current_streak} Days</p>
          <p className="mt-2 text-xs text-gray-500">Longest Streak</p>
          <p className="text-xl font-bold">{s.longest_streak} Days 🏅</p>
        </section>
      </div>
      <section className="card mt-4 p-5 text-sm">
        <h3 className="font-bold">Account Details</h3>
        <p className="mt-2 text-gray-500">Name</p>
        {own ? (
          <form onSubmit={saveName} className="mt-1 flex max-w-sm gap-2">
            <input className="input py-1.5" value={name} maxLength={60} onChange={(e) => { setName(e.target.value); setSaved(false); }} aria-label="Display name" />
            <button className="btn py-1.5 text-sm" disabled={!name.trim() || name.trim() === p.name}>{saved ? "Saved" : "Save"}</button>
          </form>
        ) : (
          <p>{p.name}</p>
        )}
        <p className="mt-2 text-gray-500">Email</p>
        <p>{p.email}</p>
        <p className="mt-2 text-gray-500">Level</p>
        <p>Level {s.level} · {s.plant.name}{p.tier ? ` · ${p.tier}` : ""}</p>
        {p.footprint && (
          <>
            <p className="mt-2 text-gray-500">Estimated monthly baseline</p>
            <p>{Math.round(p.footprint.total)} kg CO2e a month (transport {Math.round(p.footprint.transportation)} kg, food {Math.round(p.footprint.food)} kg)</p>
          </>
        )}
        {own && <Link href="/survey" className="btn-outline mt-4 inline-block">Retake Survey</Link>}
      </section>
    </main>
  );
}

function Tile({ value, label, sub }: { value: string; label: string; sub: string }) {
  return (
    <div className="card p-5">
      <p className="text-3xl font-bold">{value}</p>
      <p className="text-sm font-semibold">{label}</p>
      <p className="text-xs text-gray-400">{sub}</p>
    </div>
  );
}

function Eq({ icon, value, label }: { icon: string; value: number | string; label: string }) {
  return (
    <div className="rounded-xl bg-mist-50 p-4">
      <div className="text-3xl" aria-hidden>{icon}</div>
      <p className="text-2xl font-bold">{value}</p>
      <p className="text-xs text-gray-500">{label}</p>
    </div>
  );
}
