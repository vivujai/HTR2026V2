"use client";
import { useEffect, useState } from "react";
import Link from "next/link";
import { api, type Stats } from "@/lib/api";

type Profile = { email: string; stats: Stats; tier: string | null; footprint: Record<string, number> | null };

export default function ProfilePage() {
  const [p, setP] = useState<Profile | null>(null);
  useEffect(() => {
    api<Profile>("/profile").then(setP).catch(() => {});
  }, []);
  if (!p) return <main className="p-6">Loading...</main>;
  const s = p.stats;
  return (
    <main className="mx-auto max-w-4xl p-6">
      <h1 className="text-3xl font-bold">Profile</h1>
      <div className="mt-6 grid grid-cols-2 gap-4 md:grid-cols-4">
        <Tile value={`${s.total_xp}`} label="Total XP" sub="Experience Points" />
        <Tile value={`Level ${s.level}`} label="Current Level" sub={`${Math.round(s.level_progress * 100)}% to next`} />
        <Tile value={`${s.co2_saved_kg}kg`} label="CO2 Saved" sub="Carbon Reduced" />
        <Tile value={`$${s.money_saved.toFixed(2)}`} label="Money Saved" sub="Total Savings" />
      </div>
      <h2 className="mt-8 text-xl font-bold">Your Environmental Impact</h2>
      <section className="card mt-3 p-5">
        <p className="text-sm text-gray-500">Your efforts are equivalent to:</p>
        <div className="mt-3 grid grid-cols-3 gap-4 text-center">
          <Eq icon="🌳" value={s.equivalents.trees_planted} label="Trees Planted" />
          <Eq icon="🚗" value={s.equivalents.miles_not_driven} label="Miles Not Driven" />
          <Eq icon="💡" value={s.equivalents.led_hours.toLocaleString()} label="Hours of LED Lights" />
        </div>
      </section>
      <div className="mt-4 grid gap-4 md:grid-cols-2">
        <section className="card p-5">
          <h3 className="font-bold">🎯 Mission Progress</h3>
          <p className="mt-2 text-4xl font-bold text-forest-700">{s.missions_completed}</p>
          <p className="text-sm text-gray-500">Missions Completed</p>
          <Link href="/missions" className="mt-2 inline-block text-sm font-semibold text-forest-700">View All Missions →</Link>
        </section>
        <section className="card p-5">
          <h3 className="font-bold">🔥 Consistency</h3>
          <p className="mt-2 text-xs text-gray-500">Current Streak</p>
          <p className="text-3xl font-bold text-forest-700">{s.current_streak} Days</p>
          <p className="mt-2 text-xs text-gray-500">Longest Streak</p>
          <p className="text-xl font-bold">{s.longest_streak} Days 🏅</p>
        </section>
      </div>
      <section className="card mt-4 p-5 text-sm">
        <h3 className="font-bold">Account Details</h3>
        <p className="mt-2 text-gray-500">Email</p>
        <p>{p.email}</p>
        <p className="mt-2 text-gray-500">Level</p>
        <p>Level {s.level} · {s.plant.name}{p.tier ? ` · ${p.tier}` : ""}</p>
        {p.footprint && (
          <>
            <p className="mt-2 text-gray-500">Estimated annual footprint</p>
            <p>{(p.footprint.total / 1000).toFixed(1)} t CO2e (transport {p.footprint.transportation} kg, food {p.footprint.food} kg, shopping {p.footprint.shopping} kg, energy {p.footprint.energy} kg)</p>
          </>
        )}
        <Link href="/survey" className="btn-outline mt-4 inline-block">Retake Survey</Link>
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
    <div className="rounded-xl bg-sage-50 p-4">
      <div className="text-3xl" aria-hidden>{icon}</div>
      <p className="text-2xl font-bold">{value}</p>
      <p className="text-xs text-gray-500">{label}</p>
    </div>
  );
}
