"use client";
import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { api, timeAgo } from "@/lib/api";

type Friend = { id: string; friendship_id: string; name: string; email: string; level: number; total_xp: number };
type Incoming = { id: string; name: string; email: string; created_at: string };
type Outgoing = { id: string; email: string; created_at: string };
type Friends = { friends: Friend[]; incoming: Incoming[]; outgoing: Outgoing[] };

export default function FriendsPage() {
  const [data, setData] = useState<Friends | null>(null);
  const [email, setEmail] = useState("");
  const [note, setNote] = useState<{ ok: boolean; text: string } | null>(null);
  const [busy, setBusy] = useState(false);

  const load = useCallback(() => api<Friends>("/friends").then(setData).catch(() => {}), []);
  useEffect(() => { load(); }, [load]);

  async function add(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setNote(null);
    try {
      const r = await api<{ message: string }>("/friends/request", { method: "POST", body: JSON.stringify({ email }) });
      setNote({ ok: true, text: r.message });
      setEmail("");
      await load();
    } catch (err) {
      setNote({ ok: false, text: (err as Error).message });
    } finally {
      setBusy(false);
    }
  }

  const act = (path: string, method: string) => api<Friends>(path, { method }).then(setData).catch(() => {});

  return (
    <main className="mx-auto max-w-3xl p-6">
      <h1 className="text-3xl font-bold">Friends</h1>
      <p className="text-sm text-gray-500">Add friends by email. Once they accept, you can see each other&apos;s profile, name, email and score.</p>

      <form onSubmit={add} className="card mt-6 flex flex-col gap-3 p-5 sm:flex-row">
        <input className="input" type="email" required placeholder="friend@example.com" value={email}
          onChange={(e) => setEmail(e.target.value)} aria-label="Friend's email" />
        <button className="btn shrink-0" disabled={busy || !email.trim()}>{busy ? "Sending..." : "Add Friend"}</button>
      </form>
      {note && <p role="status" className={`mt-2 text-sm ${note.ok ? "text-leaf-600" : "text-blush-500"}`}>{note.text}</p>}

      {!data ? <p className="mt-6">Loading...</p> : (
        <>
          {data.incoming.length > 0 && (
            <>
              <h2 className="mt-8 text-lg font-bold">Friend Requests <span className="pill ml-1">{data.incoming.length}</span></h2>
              <div className="mt-3 flex flex-col gap-3">
                {data.incoming.map((r) => (
                  <div key={r.id} className="card flex items-center gap-3 p-4">
                    <Avatar name={r.name} />
                    <div className="min-w-0 flex-1">
                      <p className="font-semibold">{r.name}</p>
                      <p className="truncate text-xs text-gray-500">{r.email} · {timeAgo(r.created_at)}</p>
                    </div>
                    <button className="btn py-1.5 text-sm" onClick={() => act(`/friends/${r.id}/accept`, "POST")}>Accept</button>
                    <button className="btn-outline py-1 text-sm" onClick={() => act(`/friends/${r.id}`, "DELETE")}>Decline</button>
                  </div>
                ))}
              </div>
            </>
          )}

          <h2 className="mt-8 text-lg font-bold">Your Friends <span className="pill ml-1">{data.friends.length}</span></h2>
          {data.friends.length === 0 && <p className="mt-3 text-sm text-gray-500">No friends yet. Add someone by email above.</p>}
          <div className="mt-3 flex flex-col gap-3">
            {data.friends.map((f) => (
              <div key={f.id} className="card flex items-center gap-3 p-4">
                <Avatar name={f.name} />
                <Link href={`/friends/${f.id}`} className="min-w-0 flex-1">
                  <p className="font-semibold">{f.name}</p>
                  <p className="truncate text-xs text-gray-500">{f.email}</p>
                </Link>
                <div className="text-right text-sm">
                  <p className="font-bold">Level {f.level}</p>
                  <p className="text-xs text-gray-500">{f.total_xp} XP</p>
                </div>
                <button className="text-xs font-semibold text-gray-400 hover:text-blush-500"
                  onClick={() => act(`/friends/${f.friendship_id}`, "DELETE")} aria-label={`Remove ${f.name}`}>Remove</button>
              </div>
            ))}
          </div>

          {data.outgoing.length > 0 && (
            <>
              <h2 className="mt-8 text-lg font-bold">Sent Requests</h2>
              <div className="mt-3 flex flex-col gap-2">
                {data.outgoing.map((r) => (
                  <div key={r.id} className="flex items-center justify-between rounded-xl bg-mist-50 px-4 py-2 text-sm">
                    <span className="truncate">{r.email} <span className="text-xs text-gray-400">· pending</span></span>
                    <button className="text-xs font-semibold text-gray-500 hover:text-blush-500" onClick={() => act(`/friends/${r.id}`, "DELETE")}>Cancel</button>
                  </div>
                ))}
              </div>
            </>
          )}
        </>
      )}
    </main>
  );
}

function Avatar({ name }: { name: string }) {
  return <div className="badge h-10 w-10 font-bold" aria-hidden>{name.slice(0, 1).toUpperCase()}</div>;
}
