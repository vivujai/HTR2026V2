"""AI Shopping Assistant: a ReAct-style LangGraph loop (think -> act -> observe) that
streams its thoughts, then returns a personalized sustainable shopping list."""
from __future__ import annotations

import json
from datetime import date
from typing import Iterator, TypedDict

from langgraph.graph import END, StateGraph

from .. import ai

MAX_STEPS = 5

SEASONAL = {  # rough US produce calendar
    "winter": ["citrus (grapefruit, oranges)", "kale", "spinach", "cabbage", "sweet potatoes", "carrots", "pears"],
    "spring": ["asparagus", "strawberries", "peas", "spinach", "radishes", "lettuce"],
    "summer": ["tomatoes", "peaches", "corn", "zucchini", "berries", "watermelon"],
    "fall": ["apples", "squash", "pumpkin", "brussels sprouts", "pears", "sweet potatoes"],
}


def season(d: date) -> str:
    return {12: "winter", 1: "winter", 2: "winter", 3: "spring", 4: "spring", 5: "spring",
            6: "summer", 7: "summer", 8: "summer"}.get(d.month, "fall")


class ShopState(TypedDict, total=False):
    query: str
    context: dict          # profile, commitments, purchases supplied by the API layer
    scratchpad: list[dict]  # [{thought, tool, observation}]
    pending_tool: str | None
    items: list[dict] | None


def make_tools(ctx: dict):
    return {
        "get_user_profile": lambda: ctx.get("profile") or {},
        "get_commitments": lambda: ctx.get("commitments") or [],
        "get_purchase_history": lambda: ctx.get("purchases") or [],
        "get_seasonal_produce": lambda: {"season": season(date.today()), "produce": SEASONAL[season(date.today())]},
    }


AGENT_PROMPT = """You are GreenQuest's sustainable shopping agent. Reason step by step (ReAct).
User request: "{query}"
Tools you can call (no arguments): {tools}
What you've done so far: {scratchpad}

Either call ONE tool you still need, or, once you know enough, write the final list.
The list should have 6-10 items: fulfil the user's saved commitments first (say so), add in-season local produce,
and finish with one habit tip (e.g. reusable bags). Each item gets an emoji, a short reason and realistic co2_saved_kg.
Return JSON, either {{"thought": str, "tool": str}} or
{{"thought": str, "final": [{{"emoji": str, "name": str, "reason": str, "co2_saved_kg": number}}]}}"""


def agent_node(state: ShopState) -> ShopState:
    tools = make_tools(state["context"])
    pad = state.get("scratchpad", [])
    data = ai.gemini_json(AGENT_PROMPT.format(
        query=state["query"], tools=list(tools), scratchpad=json.dumps(pad)[:6000]))
    if not isinstance(data, dict):
        return _scripted_step(state)
    if data.get("final") and isinstance(data["final"], list):
        return {"scratchpad": pad + [{"thought": data.get("thought", "")}], "items": _clean(data["final"]),
                "pending_tool": None}
    tool = data.get("tool")
    if tool not in tools or len(pad) >= MAX_STEPS:
        return _scripted_step(state)
    return {"scratchpad": pad + [{"thought": data.get("thought", ""), "tool": tool}], "pending_tool": tool}


def tool_node(state: ShopState) -> ShopState:
    pad = list(state["scratchpad"])
    tool = state["pending_tool"]
    pad[-1] = {**pad[-1], "observation": make_tools(state["context"])[tool]()}
    return {"scratchpad": pad, "pending_tool": None}


def route(state: ShopState) -> str:
    return "tools" if state.get("pending_tool") else END


SCRIPT = [
    ("I need to retrieve the user's purchase history and saved commitments to personalize the list.", "get_commitments"),
    ("Let me check what they bought recently so I can suggest swaps.", "get_purchase_history"),
    ("I should check which produce is in season right now, since local seasonal food has lower transport emissions.", "get_seasonal_produce"),
    ("I'll look at their profile for diet preferences before writing the list.", "get_user_profile"),
]


def _scripted_step(state: ShopState) -> ShopState:
    """Deterministic agent used without a Gemini key (or if Gemini misbehaves)."""
    pad = state.get("scratchpad", [])
    done = {p.get("tool") for p in pad}
    for thought, tool in SCRIPT:
        if tool not in done:
            return {"scratchpad": pad + [{"thought": thought, "tool": tool}], "pending_tool": tool}
    return {"scratchpad": pad + [{"thought": "I have everything I need. Building a list around their commitments and the season."}],
            "items": _fallback_list(state["context"]), "pending_tool": None}


def _fallback_list(ctx: dict) -> list[dict]:
    items = [{"emoji": "🌱", "name": c["alternative"], "reason": f"Fulfils your commitment to swap {c['item'].title()}.",
              "co2_saved_kg": round(float(c.get("co2_saved_kg") or 0.1), 2)} for c in (ctx.get("commitments") or [])[:5]]
    produce = SEASONAL[season(date.today())]
    diet = (ctx.get("profile") or {}).get("diet")
    for p in produce[:4]:
        items.append({"emoji": "🥬", "name": f"Local {p.split(' (')[0].title()}",
                      "reason": f"{p.split(' (')[0].title()} is in season, so it travels less and skips cold storage.",
                      "co2_saved_kg": 0.2})
    if diet not in ("vegan", "vegetarian"):
        items.append({"emoji": "🫘", "name": "Dry Beans or Lentils",
                      "reason": "Swap one meat meal for beans: same protein, a fraction of the emissions.", "co2_saved_kg": 1.5})
    items.append({"emoji": "🛍️", "name": "Reusable Shopping Bags",
                  "reason": "Bring your own bags and skip the single-use plastic.", "co2_saved_kg": 0.05})
    return items


def _clean(items: list) -> list[dict]:
    out = []
    for i in items[:12]:
        if isinstance(i, dict) and i.get("name"):
            try:
                kg = round(min(max(float(i.get("co2_saved_kg") or 0), 0), 20), 2)
            except (TypeError, ValueError):
                kg = 0.0
            out.append({"emoji": str(i.get("emoji") or "🛒")[:4], "name": str(i["name"])[:80],
                        "reason": str(i.get("reason") or "")[:240], "co2_saved_kg": kg})
    return out


def build_graph():
    g = StateGraph(ShopState)
    g.add_node("agent", agent_node)
    g.add_node("tools", tool_node)
    g.set_entry_point("agent")
    g.add_conditional_edges("agent", route, {"tools": "tools", END: END})
    g.add_edge("tools", "agent")
    return g.compile()


shop_graph = build_graph()


def stream(query: str, context: dict) -> Iterator[dict]:
    """Yields {"type": "thought", "text"} events, then {"type": "list", "items"}."""
    items = None
    for update in shop_graph.stream({"query": query, "context": context, "scratchpad": []},
                                    stream_mode="updates", config={"recursion_limit": 40}):
        out = update.get("agent")
        if out:
            yield {"type": "thought", "text": out["scratchpad"][-1]["thought"]}
            items = out.get("items") or items
    yield {"type": "list", "items": items or _fallback_list(context)}
