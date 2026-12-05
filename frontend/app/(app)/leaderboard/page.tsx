"use client";
import { useEffect, useState } from "react";
import Link from "next/link";
import { api } from "@/lib/api";

type Row = { id: string; rank: number; name: string; email: string; level: number; total_xp: number; me: boolean };

const MEDAL: Record<number, string> = { 1: "🥇", 2: "🥈", 3: "🥉" };

export default function LeaderboardPage() {
  const [rows, setRows] = useState<Row[] | null>(null);
  const [error, setError] = useState("");
  useEffect(() => {
    api<Row[]>("/leaderboard").then(setRows).catch((e) => setError(e.message));
  }, []);

  return (
    <main className="mx-auto max-w-3xl p-6">
      <h1 className="text-3xl font-bold">Leaderboard</h1>
      <p className="text-sm text-gray-500">See how you stack up against your friends by total XP.</p>
      {error && <p className="mt-6 text-sm text-blush-500">{error}</p>}
      {!rows && !error && <p className="mt-6">Loading...</p>}
      {rows && (
        <ol className="mt-6 flex flex-col gap-3">
          {rows.map((r) => {
            const body = (
              <>
                <span className="w-10 text-center text-xl font-bold">{MEDAL[r.rank] ?? r.rank}</span>
                <div className="badge h-10 w-10 font-bold" aria-hidden>{r.name.slice(0, 1).toUpperCase()}</div>
                <div className="min-w-0 flex-1">
                  <p className="font-semibold">{r.name}{r.me && <span className="pill ml-2">You</span>}</p>
                  <p className="truncate text-xs text-gray-500">{r.email}</p>
                </div>
                <div className="text-right text-sm">
                  <p className="font-bold">{r.total_xp} XP</p>
                  <p className="text-xs text-gray-500">Level {r.level}</p>
                </div>
              </>
            );
            const cls = `card flex items-center gap-3 p-4 ${r.me ? "border-2! border-leaf-500! bg-leaf-100!" : ""}`;
            return (
              <li key={r.id}>
                {r.me ? <div className={cls}>{body}</div> : <Link href={`/friends/${r.id}`} className={cls}>{body}</Link>}
              </li>
            );
          })}
        </ol>
      )}
      {rows?.length === 1 && (
        <p className="mt-4 text-sm text-gray-500">
          It&apos;s just you so far. <Link href="/friends" className="font-semibold text-navy-700">Add friends</Link> to compete.
        </p>
      )}
    </main>
  );
}
