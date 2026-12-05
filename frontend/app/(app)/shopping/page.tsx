"use client";
import { useState } from "react";
import { API, token } from "@/lib/api";
import { useStats } from "@/components/AppShell";

type Item = { emoji: string; name: string; reason: string; co2_saved_kg: number };

export default function ShoppingPage() {
  const { refresh } = useStats();
  const [query, setQuery] = useState("");
  const [thoughts, setThoughts] = useState<string[]>([]);
  const [items, setItems] = useState<Item[] | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [newItem, setNewItem] = useState("");

  async function generate() {
    setBusy(true);
    setError("");
    setThoughts([]);
    setItems(null);
    try {
      const res = await fetch(`${API}/shopping/generate`, {
        method: "POST",
        headers: { "Content-Type": "application/json", Authorization: `Bearer ${token()}` },
        body: JSON.stringify({ query }),
      });
      if (!res.ok || !res.body) throw new Error(`Request failed (${res.status})`);
      const reader = res.body.getReader();
      const dec = new TextDecoder();
      let buf = "";
      for (;;) {
        const { value, done } = await reader.read();
        if (done) break;
        buf += dec.decode(value, { stream: true });
        const chunks = buf.split("\n\n");
        buf = chunks.pop() ?? "";
        for (const c of chunks) {
          if (!c.startsWith("data: ")) continue;
          const ev = JSON.parse(c.slice(6));
          if (ev.type === "thought") setThoughts((t) => [...t, ev.text]);
          if (ev.type === "list") setItems(ev.items);
        }
      }
      refresh();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  function download() {
    if (!items) return;
    const text = items.map((i) => `${i.emoji} ${i.name}${i.reason ? ` (${i.reason})` : ""}`).join("\n");
    const url = URL.createObjectURL(new Blob([`Sustainable Shopping List\n\n${text}\n`], { type: "text/plain" }));
    const a = Object.assign(document.createElement("a"), { href: url, download: "sustainable-shopping-list.txt" });
    a.click();
    URL.revokeObjectURL(url);
  }

  return (
    <main className="mx-auto max-w-3xl p-6">
      <h1 className="text-3xl font-bold">AI Shopping Assistant</h1>
      <p className="text-sm text-gray-500">Get personalized sustainable shopping recommendations</p>
      <div className="card mt-6 p-5">
        <label htmlFor="q" className="text-sm text-gray-600">Where are you shopping?</label>
        <div className="mt-2 flex gap-3">
          <input id="q" className="input" value={query} onChange={(e) => setQuery(e.target.value)} placeholder="I'm going to the grocery store, help me shop sustainably" onKeyDown={(e) => e.key === "Enter" && query.trim().length >= 3 && !busy && generate()} />
          <button className="btn shrink-0" disabled={busy || query.trim().length < 3} onClick={generate}>{busy ? "Thinking..." : "Generate"}</button>
        </div>
      </div>
      {error && <p className="mt-3 text-sm text-red-600" role="alert">{error}</p>}
      {busy && thoughts.length > 0 && (
        <div className="card mt-4 flex items-start gap-3 p-4 text-sm text-gray-600" aria-live="polite">
          <span className="mt-1 h-3 w-3 shrink-0 animate-pulse rounded-full bg-teal-400" />
          {thoughts[thoughts.length - 1]}
        </div>
      )}
      {items && (
        <section className="card mt-6 p-5">
          <div className="flex items-center justify-between">
            <h2 className="text-lg font-bold">✅ Your Shopping List</h2>
            <div className="flex gap-2">
              <button className="rounded-lg bg-mint-100 px-3 py-1.5 text-sm font-semibold text-forest-700" onClick={() => document.getElementById("add")?.focus()}>+ Add Item</button>
              <button className="rounded-lg bg-indigo-100 px-3 py-1.5 text-sm font-semibold text-indigo-700" onClick={download}>💾 Download</button>
            </div>
          </div>
          <ul className="mt-4 flex flex-col gap-2">
            {items.map((it, i) => (
              <li key={i} className="flex items-start gap-3 rounded-lg bg-sage-50 p-3">
                <span aria-hidden>{it.emoji}</span>
                <div className="flex-1 text-sm">
                  <p className="font-bold">{it.name}</p>
                  {it.reason && <p className="text-gray-600">{it.reason}</p>}
                  {it.co2_saved_kg > 0 && <p className="text-xs font-semibold text-forest-700">💚 Saves {it.co2_saved_kg} kg CO2</p>}
                </div>
                <button aria-label={`Remove ${it.name}`} className="text-red-400 hover:text-red-600" onClick={() => setItems(items.filter((_, j) => j !== i))}>✕</button>
              </li>
            ))}
          </ul>
          <form
            className="mt-3 flex gap-2"
            onSubmit={(e) => {
              e.preventDefault();
              if (!newItem.trim()) return;
              setItems([...items, { emoji: "🛒", name: newItem.trim(), reason: "", co2_saved_kg: 0 }]);
              setNewItem("");
            }}
          >
            <input id="add" className="input text-sm" placeholder="Add your own item" value={newItem} onChange={(e) => setNewItem(e.target.value)} />
            <button className="btn-outline shrink-0">Add</button>
          </form>
          {thoughts.length > 0 && (
            <details className="mt-4 text-sm text-gray-500">
              <summary className="cursor-pointer">How the agent reasoned ({thoughts.length} steps)</summary>
              <ol className="mt-2 list-decimal pl-5">{thoughts.map((t, i) => <li key={i}>{t}</li>)}</ol>
            </details>
          )}
        </section>
      )}
    </main>
  );
}
