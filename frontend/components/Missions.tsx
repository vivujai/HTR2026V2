"use client";
import { useCallback, useEffect, useState } from "react";
import { api, CATEGORY_ICON, type Mission } from "@/lib/api";
import { useStats } from "./AppShell";

export function useMissions() {
  const [missions, setMissions] = useState<Mission[]>([]);
  const { refresh } = useStats();
  const load = useCallback(() => api<Mission[]>("/missions").then(setMissions).catch(() => {}), []);
  useEffect(() => {
    load();
  }, [load]);
  async function complete(id: string) {
    await api(`/missions/${id}/complete`, { method: "POST" });
    await Promise.all([load(), refresh()]);
    window.dispatchEvent(new Event("eq:activity"));
  }
  return { missions, complete };
}

export function MissionCard({ m, onComplete }: { m: Mission; onComplete?: (id: string) => Promise<void> }) {
  const [busy, setBusy] = useState(false);
  const done = m.status === "completed";
  return (
    <div className={`card p-5 ${done ? "opacity-70" : ""}`}>
      <div className="flex items-start justify-between gap-3">
        <div className="flex items-center gap-3">
          <span className="flex h-9 w-9 items-center justify-center rounded-lg bg-sage-100 text-lg" aria-hidden>{CATEGORY_ICON[m.category] ?? "🌿"}</span>
          <div>
            <h3 className="font-bold">{m.title}</h3>
            <p className="text-xs capitalize text-gray-500">{m.category}</p>
          </div>
        </div>
        <span className="pill">+{m.xp} XP</span>
      </div>
      <p className="mt-3 text-sm text-gray-700">{m.description}</p>
      <div className="mt-3 flex gap-4 text-xs text-gray-600">
        <span>🌍 {m.co2_kg}kg CO2</span>
        {m.money_saved > 0 && <span>💰 ${m.money_saved.toFixed(2)} saved</span>}
      </div>
      {onComplete && !done && (
        <button
          className="btn mt-4 w-full"
          disabled={busy}
          onClick={async () => {
            setBusy(true);
            await onComplete(m.id).finally(() => setBusy(false));
          }}
        >
          {busy ? "Completing..." : "Complete Mission"}
        </button>
      )}
      {done && <p className="mt-3 text-sm font-semibold text-forest-700">✓ Completed</p>}
    </div>
  );
}
