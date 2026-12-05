"use client";
import { useCallback, useEffect, useState } from "react";
import { api, CATEGORY_ICON, timeAgo, type Activity } from "@/lib/api";
import { useStats } from "./AppShell";

const KIND_ICON: Record<string, string> = { receipt: "🧾", commitment: "🤝", shopping: "🛒" };

export default function ActivityLog() {
  const { refresh } = useStats();
  const [items, setItems] = useState<Activity[]>([]);
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const load = useCallback(() => api<Activity[]>("/activities").then(setItems).catch(() => {}), []);
  useEffect(() => {
    load();
    window.addEventListener("eq:activity", load);
    return () => window.removeEventListener("eq:activity", load);
  }, [load]);

  async function submit() {
    setBusy(true);
    setError("");
    try {
      await api("/activities/log", { method: "POST", body: JSON.stringify({ text }) });
      setText("");
      await Promise.all([load(), refresh()]);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <aside className="w-80 shrink-0 border-l border-mist-200 bg-white p-5">
      <h2 className="text-lg font-bold">Quick Activity Log</h2>
      <textarea
        className="input mt-3 h-24 resize-none text-sm"
        placeholder="What eco-friendly thing did you do today? Examples: I took the bus to work. Had a plant-based lunch"
        value={text}
        onChange={(e) => setText(e.target.value)}
        maxLength={300}
        aria-label="Describe an eco-friendly action"
      />
      {error && <p className="mt-1 text-sm text-red-600" role="alert">{error}</p>}
      <button className="btn mt-2 w-full" disabled={busy || text.trim().length < 3} onClick={submit}>
        {busy ? "Calculating impact..." : "Log Activity"}
      </button>
      <h3 className="mt-6 text-sm font-bold">Recent Activity</h3>
      {items.length === 0 ? (
        <p className="mt-6 text-center text-sm text-gray-500">No activities yet. Start logging your eco-friendly actions!</p>
      ) : (
        <ul className="mt-3 flex flex-col gap-2">
          {items.slice(0, 15).map((a) => (
            <li key={a.id} className="flex gap-3 rounded-lg bg-mist-50 p-3">
              <span aria-hidden>{KIND_ICON[a.kind] ?? CATEGORY_ICON[a.category] ?? "🌿"}</span>
              <div className="min-w-0 text-sm">
                <p className="font-semibold">{a.text}</p>
                <div className="mt-1 flex flex-wrap items-center gap-2 text-xs text-gray-600">
                  <span className="pill">+{a.xp} XP</span>
                  {a.co2_kg > 0 && <span>🌍 {a.co2_kg}kg CO2</span>}
                  {a.money_saved > 0 && <span>💰 ${a.money_saved.toFixed(2)}</span>}
                </div>
                <p className="mt-1 text-[11px] text-gray-400">{timeAgo(a.created_at)}</p>
              </div>
            </li>
          ))}
        </ul>
      )}
    </aside>
  );
}
