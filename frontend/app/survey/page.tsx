"use client";
import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { api, token } from "@/lib/api";

type Q = { id: string; section: string; title: string; multi?: boolean; art: string; options: [string, string][] };

const QUESTIONS: Q[] = [
  { id: "commute_mode", section: "Transportation", art: "🛴", title: "How do you usually get to work/school?", options: [["drive_alone", "I drive alone"], ["carpool", "I carpool with others"], ["public", "Public transportation (bus, train, subway)"], ["bike", "I bike"], ["walk", "I walk"], ["home", "I work/study from home"], ["mix", "Mix of multiple methods"]] },
  { id: "commute_distance", section: "Transportation", art: "🛣️", title: "How far is your typical one-way commute?", options: [["under_5", "Under 5 miles"], ["5_15", "5-15 miles"], ["15_30", "15-30 miles"], ["over_30", "More than 30 miles"]] },
  { id: "flights", section: "Transportation", art: "✈️", title: "How often do you fly per year?", options: [["never", "Never or almost never"], ["1_2", "1-2 times"], ["3_5", "3-5 times"], ["6_10", "6-10 times"], ["10_plus", "More than 10 times"]] },
  { id: "diet", section: "Food & Diet", art: "🍳", title: "How would you describe your current diet?", options: [["meat_most", "I eat meat with most meals"], ["meat_several", "I eat meat several times a week"], ["meat_occasional", "I eat meat occasionally (1-2x/week)"], ["pescatarian", "Pescatarian (fish but no meat)"], ["vegetarian", "Vegetarian"], ["vegan", "Vegan"]] },
  { id: "eat_out", section: "Food & Diet", art: "🛵", title: "How often do you eat out or order takeout/delivery?", options: [["daily", "Daily or almost daily"], ["4_6_week", "4-6 times per week"], ["2_3_week", "2-3 times per week"], ["weekly", "Once a week"], ["monthly", "A few times a month"], ["rarely", "Rarely (once a month or less)"]] },
  { id: "cooking", section: "Food & Diet", art: "👩‍🍳", title: "Do you currently meal prep or cook at home?", options: [["meal_prep", "Yes, I meal prep regularly (3+ times/week)"], ["most_days", "I cook at home most days but don't meal prep"], ["occasionally", "I cook occasionally (2-3x/week)"], ["rarely", "Rarely, I mostly eat out or order in"], ["never", "I don't cook at all"]] },
  { id: "grocery_habits", section: "Food & Diet", art: "🛒", multi: true, title: "When shopping for groceries, do you...?", options: [["convenient", "Buy whatever looks good/convenient"], ["local", "Look for local or seasonal produce"], ["origin", "Check where products are from"], ["organic", "Buy organic when possible"], ["price", "Focus on price above all else"], ["plan", "Plan meals before shopping"], ["list", "Use a shopping list"]] },
  { id: "clothing", section: "Shopping & Consumption", art: "🛍️", title: "How often do you buy new clothing?", options: [["monthly", "Monthly or more often"], ["2_3_months", "Every 2-3 months"], ["few_year", "A few times a year (3-4)"], ["1_2_year", "1-2 times per year"], ["rarely", "Rarely (less than once a year)"]] },
  { id: "nonfood_where", section: "Shopping & Consumption", art: "🖥️", title: "Where do you primarily shop for non-food items?", options: [["online", "Mostly online (Amazon, etc.)"], ["big_box", "Big box stores (Target, Walmart)"], ["local", "Local/small businesses"], ["thrift", "Thrift stores or secondhand"], ["mix", "Mix of different places"]] },
  { id: "need_something", section: "Shopping & Consumption", art: "🏷️", title: "When you need something, you typically...?", options: [["buy_new", "Buy it new immediately"], ["deals", "Search for deals first, then buy new"], ["borrow", "Check if I can borrow it"], ["secondhand", "Look for secondhand options first"], ["make_do", "Try to make do without it"]] },
  { id: "housing", section: "Home & Energy", art: "🏘️", title: "What type of housing do you live in?", options: [["house", "House (I own or rent)"], ["apartment", "Apartment"], ["dorm", "College dorm"], ["shared", "Shared housing/roommates"], ["family", "Living with family"]] },
  { id: "energy_control", section: "Home & Energy", art: "🔌", title: "How much control do you have over energy use in your home?", options: [["full", "Full control (own home, pay utilities)"], ["some", "Some control (rent, pay utilities)"], ["limited", "Limited control (some utilities included)"], ["none", "No control (dorm, utilities included, live with parents)"]] },
  { id: "habits", section: "Lifestyle & Habits", art: "♻️", multi: true, title: "Which of these do you already do regularly?", options: [["bottle", "Use reusable water bottles"], ["bags", "Use reusable shopping bags"], ["recycle", "Recycle at home"], ["compost", "Compost food scraps"], ["unplug", "Unplug devices when not in use"], ["led", "Use energy-efficient lightbulbs"], ["showers", "Take short showers"], ["none", "None of these yet"]] },
  { id: "awareness", section: "Lifestyle & Habits", art: "🧭", title: "What best describes your current awareness of your carbon footprint?", options: [["no_idea", "I have no idea what my carbon footprint is"], ["rough", "I have a rough sense but haven't measured it"], ["calculated", "I've calculated it before"], ["tracking", "I actively track and try to reduce it"]] },
  { id: "time", section: "Commitment & Motivation", art: "⏳", title: "How much time can you realistically dedicate to sustainability efforts weekly?", options: [["5_15", "5-15 minutes (just quick wins)"], ["15_30", "15-30 minutes (a few small changes)"], ["30_60", "30-60 minutes (multiple actions)"], ["1h_plus", "1+ hours (significant lifestyle changes)"]] },
  { id: "motivation", section: "Commitment & Motivation", art: "💚", title: "What's your main motivation for reducing your carbon footprint?", options: [["money", "Save money on everyday expenses"], ["environment", "Help the environment/planet"], ["both", "Both equally"], ["social", "Social reasons (friends/community doing it)"], ["curious", "Just curious to learn more"]] },
  { id: "achievable", section: "Commitment & Motivation", art: "🌍", title: "What kind of changes feel most achievable for you right now?", options: [["tiny", "Tiny habits I can do daily (unplug charger, use reusable cup)"], ["weekly", "Small weekly actions (Meatless Monday, walk instead of drive)"], ["monthly", "Monthly commitments (buy secondhand, meal prep)"], ["bigger", "Bigger lifestyle shifts (change commute, diet changes)"], ["all", "I'm ready for all of it!"]] },
];

export default function SurveyPage() {
  const router = useRouter();
  const [i, setI] = useState(0);
  const [answers, setAnswers] = useState<Record<string, string | string[]>>({});
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!token()) router.replace("/login");
  }, [router]);

  const q = QUESTIONS[i];
  const val = answers[q.id];
  const answered = q.multi ? Array.isArray(val) && val.length > 0 : !!val;
  const last = i === QUESTIONS.length - 1;

  function pick(v: string) {
    if (!q.multi) return setAnswers({ ...answers, [q.id]: v });
    let cur = (Array.isArray(val) ? val : []).filter((x) => x !== "none");
    if (v === "none") cur = [];
    cur = cur.includes(v) ? cur.filter((x) => x !== v) : [...cur, v];
    setAnswers({ ...answers, [q.id]: cur });
  }

  async function finish() {
    setLoading(true);
    setError("");
    try {
      await api("/missions/generate", { method: "POST", body: JSON.stringify({ answers }) });
      router.replace("/dashboard");
    } catch (e) {
      setError((e as Error).message);
      setLoading(false);
    }
  }

  if (loading)
    return (
      <main className="flex min-h-screen items-center justify-center p-6">
        <div className="screen flex flex-col items-center gap-4 p-10">
        <div className="h-12 w-12 animate-spin rounded-full border-4 border-mist-200 border-t-navy-700" />
        <h2 className="text-xl font-bold">Finding your biggest opportunities...</h2>
        <p className="text-sm text-gray-500">This may take a few seconds.</p>
        </div>
      </main>
    );

  return (
    <main className="min-h-screen">
      <div className="h-1.5 bg-white/40">
        <div className="h-full bg-navy-700 transition-all" style={{ width: `${((i + 1) / QUESTIONS.length) * 100}%` }} />
      </div>
      <div className="flex min-h-[calc(100vh-6px)] items-center justify-center gap-16 p-6">
        <div className="hidden text-[150px] lg:block" aria-hidden>{q.art}</div>
        <div className="screen w-full max-w-md p-7">
          <p className="text-xs font-semibold text-navy-700">{q.section}</p>
          <p className="text-[11px] text-gray-400">Question {i + 1} of {QUESTIONS.length}</p>
          <h1 className="mb-5 mt-1 text-xl font-bold">{q.title}</h1>
          <div className="flex flex-col gap-2.5" role={q.multi ? "group" : "radiogroup"}>
            {q.options.map(([v, label]) => {
              const on = q.multi ? Array.isArray(val) && val.includes(v) : val === v;
              return (
                <button
                  key={v}
                  type="button"
                  role={q.multi ? "checkbox" : "radio"}
                  aria-checked={on}
                  onClick={() => pick(v)}
                  className={`flex items-center gap-3 rounded-2xl border px-4 py-2.5 text-left text-sm transition ${on ? "border-leaf-500 bg-leaf-100" : "border-mist-200 hover:bg-mist-50"}`}
                >
                  <span className={`flex h-4 w-4 shrink-0 items-center justify-center border-2 ${q.multi ? "rounded" : "rounded-full"} ${on ? "border-navy-700 bg-navy-700 text-[10px] text-white" : "border-gray-400"}`}>
                    {on && (q.multi ? "✓" : "")}
                  </span>
                  {label}
                </button>
              );
            })}
          </div>
          {error && <p className="mt-3 text-sm text-red-600" role="alert">{error}</p>}
          <div className="mt-6 flex gap-3">
            {i > 0 && <button className="btn-outline border-mist-200 text-gray-600" onClick={() => setI(i - 1)}>Back</button>}
            <button className="btn flex-1" disabled={!answered} onClick={() => (last ? finish() : setI(i + 1))}>
              {last ? "Complete Survey" : "Next"}
            </button>
          </div>
        </div>
        <div className="hidden w-[150px] lg:block" />
      </div>
    </main>
  );
}
