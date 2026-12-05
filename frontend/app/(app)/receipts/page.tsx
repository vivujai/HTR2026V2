"use client";
import { useEffect, useRef, useState } from "react";
import { api } from "@/lib/api";
import { useStats } from "@/components/AppShell";

type Item = {
  name: string;
  price: number;
  co2_kg: number;
  high_impact: boolean;
  alternative: null | { name: string; co2_kg: number; save_pct: number; reason: string };
};
type Receipt = { id: string; store: string; purchase_date: string | null; items: Item[]; total_co2_kg: number; created_at: string; xp_earned?: number; demo?: boolean };

export default function ReceiptsPage() {
  const { refresh } = useStats();
  const [history, setHistory] = useState<Receipt[]>([]);
  const [current, setCurrent] = useState<Receipt | null>(null);
  const [preview, setPreview] = useState<string | null>(null);
  const [phase, setPhase] = useState<"idle" | "scanning" | "done">("idle");
  const [picked, setPicked] = useState<number[]>([]);
  const [saved, setSaved] = useState<string>("");
  const [error, setError] = useState("");
  const upload = useRef<HTMLInputElement>(null);
  const camera = useRef<HTMLInputElement>(null);

  const load = () => api<Receipt[]>("/receipts").then(setHistory).catch(() => {});
  useEffect(() => {
    load();
  }, []);

  async function scan(file: File) {
    setError("");
    setSaved("");
    setPicked([]);
    setPreview(URL.createObjectURL(file));
    setPhase("scanning");
    const fd = new FormData();
    fd.append("file", file);
    try {
      const r = await api<Receipt>("/receipts/scan", { method: "POST", body: fd });
      setCurrent(r);
      setPhase("done");
      load();
      refresh();
      window.dispatchEvent(new Event("eq:activity"));
    } catch (e) {
      setError((e as Error).message);
      setPhase("idle");
    }
  }

  async function commit() {
    if (!current) return;
    try {
      const r = await api<{ committed: number; xp_earned: number }>(`/receipts/${current.id}/commit`, {
        method: "POST",
        body: JSON.stringify({ item_indexes: picked }),
      });
      setSaved(`Saved ${r.committed} commitments, +${r.xp_earned} XP! The Shopping Assistant will use them.`);
      refresh();
      window.dispatchEvent(new Event("eq:activity"));
    } catch (e) {
      setError((e as Error).message);
    }
  }

  function reset() {
    setPhase("idle");
    setCurrent(null);
    setPreview(null);
  }

  const onFile = (e: React.ChangeEvent<HTMLInputElement>) => {
    const f = e.target.files?.[0];
    if (f) scan(f);
    e.target.value = "";
  };

  return (
    <div className="flex min-h-screen">
      <main className="mx-auto w-full max-w-3xl flex-1 p-6">
        <h1 className="text-3xl font-bold">Receipt Scanner</h1>
        <p className="text-sm text-gray-500">Upload a receipt to see the carbon footprint of your purchases</p>
        <input ref={upload} type="file" accept="image/*,application/pdf" hidden onChange={onFile} />
        <input ref={camera} type="file" accept="image/*" capture="environment" hidden onChange={onFile} />
        {error && <p className="mt-3 text-sm text-red-600" role="alert">{error}</p>}

        {phase === "idle" && (
          <div className="mt-6 grid grid-cols-2 gap-4">
            <DropTile icon="📄" title="Upload Receipt" sub="Drag & drop or click to browse" onClick={() => upload.current?.click()} onDrop={scan} />
            <DropTile icon="📷" title="Take Photo" sub="Use your camera" onClick={() => camera.current?.click()} />
          </div>
        )}

        {phase === "scanning" && (
          <div className="mt-6 flex flex-col gap-4">
            {preview && (
              <div className="card flex justify-center p-4">
                {/* eslint-disable-next-line @next/next/no-img-element */}
                <img src={preview} alt="Receipt preview" className="max-h-64 rounded" />
              </div>
            )}
            <div className="rounded-lg bg-mint-200 py-2.5 text-center font-semibold text-forest-800">Scanning...</div>
            <div className="card flex flex-col items-center gap-3 p-8">
              <div className="h-10 w-10 animate-spin rounded-full border-4 border-sage-200 border-t-forest-700" />
              <p className="font-semibold">Finding better alternatives...</p>
            </div>
          </div>
        )}

        {phase === "done" && current && (
          <div className="mt-6 flex flex-col gap-4">
            {current.demo && (
              <p className="rounded-lg bg-amber-50 p-3 text-sm text-amber-800">
                Demo result: add a GEMINI_API_KEY to the backend to read your real receipt.
              </p>
            )}
            <div className="card flex flex-wrap items-center gap-8 p-5">
              <div>
                <p className="font-bold">{current.store}</p>
                <p className="text-xs text-gray-500">{current.purchase_date ?? new Date(current.created_at).toLocaleDateString()}</p>
              </div>
              <div>
                <p className="text-xs text-gray-500">Total Items</p>
                <p className="text-2xl font-bold">{current.items.length}</p>
              </div>
              <div>
                <p className="text-xs text-gray-500">Total Carbon Impact</p>
                <p className="text-2xl font-bold text-forest-700">{current.total_co2_kg} kg CO2</p>
              </div>
              {current.xp_earned ? <span className="pill">+{current.xp_earned} XP</span> : null}
            </div>
            <h2 className="text-lg font-bold">Items Breakdown</h2>
            {current.items.map((it, idx) => {
              const on = picked.includes(idx);
              return (
                <div key={idx} className={`card grid gap-4 border-l-4 p-5 md:grid-cols-2 ${it.high_impact ? "border-red-500" : "border-amber-400"}`}>
                  <div>
                    <p className="font-bold">{it.name}</p>
                    <p className="text-sm text-gray-500">${it.price.toFixed(2)}</p>
                    <p className={`mt-1 font-semibold ${it.high_impact ? "text-red-600" : "text-amber-600"}`}>
                      {it.co2_kg} kg CO2 {it.high_impact && "⚠️"}
                    </p>
                  </div>
                  {it.alternative ? (
                    <div className="rounded-lg bg-mint-100 p-3 text-sm">
                      <p className="font-bold text-forest-700">💡 Better Alternative</p>
                      <p className="mt-1">{it.alternative.name}</p>
                      <p className="text-forest-700">{it.alternative.co2_kg} kg CO2 ✓</p>
                      <p className="font-semibold text-forest-700">Save: {it.alternative.save_pct}% carbon</p>
                      <p className="mt-1 text-xs text-gray-600">{it.alternative.reason}</p>
                      <button
                        className={`mt-2 w-full ${on ? "btn" : "btn-outline"}`}
                        onClick={() => setPicked(on ? picked.filter((p) => p !== idx) : [...picked, idx])}
                        aria-pressed={on}
                      >
                        {on ? "✓ Committed" : "I'll try this next time"}
                      </button>
                    </div>
                  ) : (
                    <p className="self-center text-sm text-forest-700">Already a low-impact choice 🌱</p>
                  )}
                </div>
              );
            })}
            <div className="card p-5">
              <h3 className="font-bold">Commit to Alternatives</h3>
              <p className="text-sm text-gray-500">You&apos;ve selected {picked.length} alternatives</p>
              <p className="mt-1 text-sm">🎯 Complete 3+ commitments = +50 bonus XP!</p>
              <button className="btn mt-3 w-full" disabled={picked.length === 0 || !!saved} onClick={commit}>Save My Commitments</button>
              {saved && <p className="mt-2 text-sm font-semibold text-forest-700">{saved}</p>}
            </div>
            <button className="rounded-lg bg-gray-700 py-2.5 font-semibold text-white hover:bg-gray-800" onClick={reset}>Scan Another Receipt</button>
          </div>
        )}
      </main>
      <aside className="w-80 shrink-0 border-l border-sage-200 bg-white p-5">
        <h2 className="text-lg font-bold">Recent Scans</h2>
        {history.length === 0 ? (
          <div className="mt-8 text-center">
            <div className="text-7xl" aria-hidden>🧑‍🌾</div>
            <p className="mt-3 font-bold">Start Tracking Your Shopping Impact</p>
            <ul className="mt-2 text-left text-sm text-gray-600">
              <li>✓ See the carbon footprint of your items</li>
              <li>✓ Get personalized lower-impact alternatives</li>
              <li>✓ Earn XP for every scan</li>
              <li>✓ Build sustainable shopping habits</li>
            </ul>
          </div>
        ) : (
          <ul className="mt-3 flex flex-col gap-2">
            {history.map((r) => (
              <li key={r.id} className="rounded-lg border border-sage-200 p-3 text-sm">
                <div className="flex justify-between">
                  <span className="font-semibold">{r.store}</span>
                  <button className="text-xs font-semibold text-forest-700" onClick={() => { setCurrent(r); setPicked([]); setSaved(""); setPhase("done"); }}>View Details</button>
                </div>
                <p className="text-xs text-gray-400">{r.purchase_date ?? new Date(r.created_at).toLocaleDateString()}</p>
                <p className="mt-1 text-xs">CO2: <b className="text-forest-700">{r.total_co2_kg} kg</b> · Items: <b>{r.items.length}</b></p>
              </li>
            ))}
          </ul>
        )}
      </aside>
    </div>
  );
}

function DropTile({ icon, title, sub, onClick, onDrop }: { icon: string; title: string; sub: string; onClick: () => void; onDrop?: (f: File) => void }) {
  const [over, setOver] = useState(false);
  return (
    <button
      className={`card flex h-48 flex-col items-center justify-center border-2 border-dashed ${over ? "border-forest-600 bg-mint-100" : "border-sage-300"}`}
      onClick={onClick}
      onDragOver={(e) => { if (onDrop) { e.preventDefault(); setOver(true); } }}
      onDragLeave={() => setOver(false)}
      onDrop={(e) => {
        e.preventDefault();
        setOver(false);
        const f = e.dataTransfer.files?.[0];
        if (f && onDrop) onDrop(f);
      }}
    >
      <span className="text-4xl" aria-hidden>{icon}</span>
      <span className="mt-2 font-bold">{title}</span>
      <span className="text-xs text-gray-500">{sub}</span>
    </button>
  );
}
