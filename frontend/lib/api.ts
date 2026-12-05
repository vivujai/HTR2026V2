export const API = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export function token() {
  return typeof window === "undefined" ? null : localStorage.getItem("eq_token");
}

export function setSession(t: string | null, email?: string) {
  if (t) {
    localStorage.setItem("eq_token", t);
    if (email) localStorage.setItem("eq_email", email);
  } else {
    localStorage.removeItem("eq_token");
    localStorage.removeItem("eq_email");
  }
}

export async function api<T = unknown>(path: string, init: RequestInit = {}): Promise<T> {
  const headers: Record<string, string> = { ...(init.headers as Record<string, string>) };
  if (!(init.body instanceof FormData) && init.body) headers["Content-Type"] = "application/json";
  const t = token();
  if (t) headers.Authorization = `Bearer ${t}`;
  const res = await fetch(`${API}${path}`, { ...init, headers });
  if (res.status === 401 && typeof window !== "undefined" && !path.startsWith("/auth")) {
    setSession(null);
    window.location.href = "/login";
  }
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    throw new Error(typeof body.detail === "string" ? body.detail : `Request failed (${res.status})`);
  }
  return res.json();
}

export type Stats = {
  total_xp: number;
  level: number;
  level_xp: number;
  level_xp_needed: number;
  level_progress: number;
  plant: { stage: number; name: string; next_stage_name: string | null; xp_until_next_stage: number };
  co2_saved_kg: number;
  money_saved: number;
  missions_completed: number;
  current_streak: number;
  longest_streak: number;
  equivalents: { trees_planted: number; miles_not_driven: number; led_hours: number };
};

export type Mission = {
  id: string;
  title: string;
  description: string;
  category: string;
  difficulty: string;
  xp: number;
  co2_kg: number;
  money_saved: number;
  status: string;
  completed_at?: string;
};

export type Activity = {
  id: string;
  kind: string;
  text: string;
  category: string;
  xp: number;
  co2_kg: number;
  money_saved: number;
  created_at: string;
};

export const CATEGORY_ICON: Record<string, string> = {
  food: "🥗",
  transportation: "🚲",
  shopping: "🛍️",
  energy: "💡",
  waste: "♻️",
  other: "🌿",
};

export function timeAgo(iso: string) {
  const s = (Date.now() - new Date(iso).getTime()) / 1000;
  if (s < 60) return "just now";
  if (s < 3600) return `${Math.floor(s / 60)} minutes ago`;
  if (s < 86400) return `${Math.floor(s / 3600)} hours ago`;
  return `${Math.floor(s / 86400)} days ago`;
}
