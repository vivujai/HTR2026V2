"""Mission generation workflow (LangGraph).

survey -> calculate CO2 -> classify profile -> identify top 3 opportunities
       -> generate 8-12 missions (Claude, or the built-in library) -> validate + sanitize
"""
from __future__ import annotations

import json
import re
from typing import TypedDict

from langgraph.graph import END, StateGraph

from .. import ai, climate, game_mechanics as gm

CATEGORIES = ["transportation", "food", "energy", "shopping"]
MEAT_FREE_DIETS = {"vegetarian", "vegan"}
MEAT_WORDS = re.compile(r"\b(meat|meatless|beef|chicken|pork|burger|steak|lamb)\b", re.I)
DAIRY_WORDS = re.compile(r"\b(dairy|cheese|milk|yogurt)\b", re.I)


class MissionState(TypedDict, total=False):
    survey: dict
    footprint: dict
    tier: str
    opportunities: list[str]
    raw_missions: list[dict]
    missions: list[dict]


def calculate_co2(state: MissionState) -> MissionState:
    return {"footprint": climate.survey_footprint(state["survey"])}


def classify_profile(state: MissionState) -> MissionState:
    """EcoQuest scoring: time, awareness, current habits and ambition each vote for a tier."""
    s = state["survey"]
    score = {"Beginner": 0, "Intermediate": 0, "Expert": 0}
    time = s.get("time")
    if time == "5_15":
        score["Beginner"] += 3
    elif time in ("15_30", "30_60"):
        score["Intermediate"] += 3
    elif time == "1h_plus":
        score["Expert"] += 3
    awareness = s.get("awareness")
    if awareness == "no_idea":
        score["Beginner"] += 2
    elif awareness == "rough":
        score["Intermediate"] += 2
    elif awareness in ("calculated", "tracking"):
        score["Expert"] += 2
    habits = [h for h in s.get("habits") or [] if h != "none"]
    score["Beginner" if not habits else "Intermediate" if len(habits) <= 3 else "Expert"] += 2
    achievable = s.get("achievable")
    if achievable == "tiny":
        score["Beginner"] += 1
    elif achievable in ("weekly", "monthly"):
        score["Intermediate"] += 1
    elif achievable in ("bigger", "all"):
        score["Expert"] += 1
    top = max(score.values())
    # Ties go to the more advanced tier, as in the reference.
    return {"tier": next(t for t in ("Expert", "Intermediate", "Beginner") if score[t] == top)}


def identify_opportunities(state: MissionState) -> MissionState:
    """EcoQuest scoring: the top 3 categories with a score above zero."""
    s = state["survey"]
    miles = climate.COMMUTE_MILES.get(s.get("commute_distance"), 0)
    scores = {
        "transportation": (3 if s.get("commute_mode") in ("drive_alone", "mix") else 0)
        + (2 if miles > 10 else 0) + (2 if s.get("flights") == "10_plus" else 0),
        "food": (3 if s.get("diet") == "meat_most" else 0)
        + (2 if s.get("eat_out") in ("daily", "4_6_week") else 0)
        + (1 if s.get("cooking") in ("never", "rarely") else 0),
        "shopping": (2 if s.get("clothing") == "monthly" else 0)
        + (2 if s.get("need_something") == "buy_new" else 0)
        + (1 if s.get("nonfood_where") == "online" else 0),
        "energy": (3 if s.get("energy_control") in ("full", "some") else 0)
        + (2 if s.get("housing") == "house" else 0),
    }
    ranked = sorted(scores, key=scores.get, reverse=True)
    return {"opportunities": [c for c in ranked[:3] if scores[c] > 0] or ["transportation", "food", "energy"]}


def generate_missions(state: MissionState) -> MissionState:
    s = state["survey"]
    prompt = f"""You are GreenQuest's mission designer. Create 10 personalized, specific, small sustainability missions.

User survey answers (JSON): {json.dumps(s)}
Baseline footprint, kg CO2e per month: {json.dumps(state['footprint'])}
Experience tier: {state['tier']}
Top opportunity categories: {state['opportunities']}

Rules:
- Most missions in the top opportunity categories; at least one quick "easy" habit.
- Fit their time budget ({s.get('time')}) and what feels achievable ({s.get('achievable')}).
- Never suggest something they already do (habits: {s.get('habits')}) or that contradicts their diet ({s.get('diet')}).
- Specific and actionable ("try one meatless lunch this week", not "reduce meat"). Never extreme changes
  (going vegan, selling a car, moving house). Positive tone, no guilt. Description 1-3 sentences.
- Mix: about 60% easy (10-20 XP), 30% medium (30-50 XP), 10% hard (60-100 XP).
- co2_kg = realistic kg CO2e saved by doing it once; money_saved in USD (0 if none).

Return JSON: {{"missions": [{{"title": str, "description": str, "category": one of {CATEGORIES},
"difficulty": "easy"|"medium"|"hard", "co2_kg": number, "money_saved": number, "xp": number}}]}}"""
    data = ai.claude_json(prompt)
    raw = data.get("missions", []) if isinstance(data, dict) else []
    return {"raw_missions": raw or library_missions(state)}


def validate_missions(state: MissionState) -> MissionState:
    diet = state["survey"].get("diet")
    seen: set[str] = set()
    out = _filter(state["raw_missions"], diet, seen)
    if len(out) < 8:  # top up from the library, same filters
        out += _filter(library_missions(state), diet, seen)[: 8 - len(out)]
    return {"missions": out[:12]}


def _filter(raw: list[dict], diet: str | None, seen: set[str]) -> list[dict]:
    out = []
    for m in raw:
        m = sanitize(m) if isinstance(m, dict) else None
        if not m or m["title"].lower() in seen:
            continue
        text = m["title"] + " " + m["description"]
        if diet in MEAT_FREE_DIETS and MEAT_WORDS.search(text):
            continue
        if diet == "vegan" and DAIRY_WORDS.search(text):
            continue
        seen.add(m["title"].lower())
        out.append(m)
    return out


def sanitize(m: dict) -> dict | None:
    try:
        title = re.sub(r"\s+", " ", str(m["title"])).strip()[:80]
        desc = re.sub(r"\s+", " ", str(m["description"])).strip()[:400]
        cat = str(m.get("category", "other")).lower()
        cat = cat if cat in CATEGORIES else "shopping" if cat == "waste" else "energy"
        co2 = round(min(max(float(m.get("co2_kg", 0)), 0.05), 50), 2)
        money = round(min(max(float(m.get("money_saved", 0)), 0), 200), 2)
        diff = m.get("difficulty") if m.get("difficulty") in gm.MISSION_XP_BANDS else _difficulty(co2)
        suggested = float(m["xp"]) if m.get("xp") else None
    except (KeyError, TypeError, ValueError):
        return None
    if len(title) < 4 or len(desc) < 10:
        return None
    return {"title": title, "description": desc, "category": cat, "difficulty": diff,
            "co2_kg": co2, "money_saved": money, "xp": gm.mission_xp(diff, co2, suggested)}


def _difficulty(co2_kg: float) -> str:
    return "easy" if co2_kg < 1.5 else "medium" if co2_kg < 3 else "hard"


# Hand-written missions used when Claude isn't configured (and to top up short lists).
LIBRARY = [
    ("food", "Triple-Threat Plant Prep", "Plan three plant-based meals this week that share one bulk ingredient, like dry beans for chili, tacos and a salad. Less waste, less effort.", 3.0, 2.5),
    ("food", "Full Meatless Monday", "Go meat-free for breakfast, lunch and dinner this Monday. Try one new plant-based recipe.", 1.5, 3.0),
    ("food", "Zero Food Waste Dinner", "Cook one dinner using only what's already in your fridge or pantry, and save the leftovers.", 1.2, 6.0),
    ("food", "Veggie Choice at the Restaurant", "Next time you eat out or order in, pick the vegetarian option.", 1.6, 1.0),
    ("food", "Swap Out One Cheese", "Replace one cheese purchase this week with a lower-impact spread like hummus.", 1.0, 1.5),
    ("shopping", "Hunt for Secondhand First", "Before buying a non-essential item new, spend 10 minutes checking a secondhand marketplace or thrift store.", 1.5, 8.0),
    ("shopping", "BYO Shopping Bag", "Bring your own reusable bag on every shopping trip this week.", 0.1, 0.0),
    ("shopping", "The 60-Minute Shopping Pause", "When you want to buy something online, wait an hour first. If you still want it, go ahead.", 2.0, 15.0),
    ("shopping", "Repair Before Replace", "Fix, mend or glue one item you'd normally throw out.", 2.5, 10.0),
    ("transportation", "Carpool Champion", "Share a ride to work or school twice this week.", 3.0, 4.0),
    ("transportation", "Walk the Short Trips", "Walk or bike any trip under one mile this week instead of driving.", 0.8, 1.0),
    ("transportation", "Bus Day", "Take public transit for one commute this week.", 2.0, 3.0),
    ("energy", "Vampire Unplug", "Unplug one device when it's fully charged or overnight.", 0.05, 0.02),
    ("energy", "Five-Minute Shower", "Keep every shower this week to five minutes.", 1.0, 1.5),
    ("energy", "Cold Wash Load", "Wash one load of laundry in cold water and air-dry it.", 0.6, 0.4),
    ("shopping", "Sort Your Recycling", "Set up a small recycling spot in your room and use it all week.", 0.5, 0.0),
    ("shopping", "Reusable Bottle Week", "Use a refillable bottle instead of buying bottled drinks for seven days.", 0.7, 7.0),
]


def library_missions(state: MissionState) -> list[dict]:
    opps = state.get("opportunities") or CATEGORIES
    rank = {c: i for i, c in enumerate(opps)}
    items = sorted(LIBRARY, key=lambda m: rank.get(m[0], 9))
    return [{"category": c, "title": t, "description": d, "co2_kg": co2, "money_saved": money}
            for c, t, d, co2, money in items]


def build_graph():
    g = StateGraph(MissionState)
    g.add_node("calculate_co2", calculate_co2)
    g.add_node("classify_profile", classify_profile)
    g.add_node("identify_opportunities", identify_opportunities)
    g.add_node("generate_missions", generate_missions)
    g.add_node("validate_missions", validate_missions)
    g.set_entry_point("calculate_co2")
    g.add_edge("calculate_co2", "classify_profile")
    g.add_edge("classify_profile", "identify_opportunities")
    g.add_edge("identify_opportunities", "generate_missions")
    g.add_edge("generate_missions", "validate_missions")
    g.add_edge("validate_missions", END)
    return g.compile()


mission_graph = build_graph()


def run(survey: dict) -> MissionState:
    return mission_graph.invoke({"survey": survey})
