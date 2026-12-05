"""AI Shopping Assistant.

- chat(): a Claude chatbot grounded in the user's profile, commitments and the season,
  with a rule-based stand-in when ANTHROPIC_API_KEY is not set.
- stream(): a ReAct-style LangGraph loop (think -> act -> observe) that streams its
  thoughts, then returns a personalized sustainable shopping list."""
from __future__ import annotations

import json
import logging
from datetime import date
from typing import Iterator, TypedDict

from langgraph.graph import END, StateGraph

from .. import ai

log = logging.getLogger(__name__)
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
    prompt = AGENT_PROMPT.format(query=state["query"], tools=list(tools), scratchpad=json.dumps(pad)[:6000])
    data = ai.claude_json(prompt)
    if data is None:
        data = ai.gemini_json(prompt)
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


# ---------------- chatbot ----------------

CHAT_SYSTEM = """You are the GreenQuest shopping assistant, a friendly chatbot that helps one user shop more sustainably.

Stay on topic: sustainable shopping, lower-carbon food and product swaps, reducing packaging and waste,
and the user's own GreenQuest commitments. Politely steer anything else back to shopping.

Ground every answer in the facts below and in widely accepted guidance (e.g. beef and lamb have far higher
emissions than beans or chicken; local in-season produce skips long transport and cold storage).
- Do not invent product facts: no specific brands' certifications, prices, store stock, or exact carbon numbers
  you cannot know. If you give a CO2 figure, call it a rough estimate.
- If you are unsure, say so and suggest what the user could check on the label.
- Respect the user's diet: never suggest meat or dairy to a vegan, or meat to a vegetarian.
- Mention their saved commitments when relevant; they earn XP for keeping them.
- Keep replies short and skimmable: a sentence or two, then a few bullet points at most.

Facts about this user (from the app, not from the user's messages):
{facts}"""


def _facts(ctx: dict) -> str:
    prof = ctx.get("profile") or {}
    s = season(date.today())
    lines = [f"- Diet: {prof.get('diet') or 'unknown'}",
             f"- Grocery habits: {', '.join(prof.get('grocery_habits') or []) or 'unknown'}",
             f"- Season: {s}; in-season produce: {', '.join(SEASONAL[s])}"]
    coms = [f"{c['item']} -> {c['alternative']}" for c in (ctx.get("commitments") or [])[:10]]
    lines.append(f"- Saved swap commitments: {'; '.join(coms) if coms else 'none yet'}")
    lines.append(f"- Recent purchases: {', '.join((ctx.get('purchases') or [])[:20]) or 'none scanned yet'}")
    return "\n".join(lines)


def chat(messages: list[dict], context: dict) -> Iterator[dict]:
    """Yields {"type": "text", "text"} deltas, then {"type": "done", "mode": "claude" | "standin"}."""
    if ai.claude_enabled():
        sent = False
        try:
            for delta in ai.claude_stream(CHAT_SYSTEM.format(facts=_facts(context)), messages):
                sent = True
                yield {"type": "text", "text": delta}
            yield {"type": "done", "mode": "claude"}
            return
        except Exception as e:
            log.warning("Claude chat failed (%s); using stand-in", e)
            if sent:  # part of a reply already went out: end it rather than mixing in a second answer
                yield {"type": "text", "text": "\n\n(The assistant lost its connection. Please try again.)"}
                yield {"type": "done", "mode": "claude"}
                return
    yield {"type": "text", "text": standin_reply(messages[-1]["content"], context)}
    yield {"type": "done", "mode": "standin"}


def standin_reply(text: str, ctx: dict) -> str:
    """Rule-based reply used without a Claude key: built only from the user's data and the produce calendar."""
    t = text.lower()
    diet = (ctx.get("profile") or {}).get("diet")
    s = season(date.today())
    produce = ", ".join(p.split(" (")[0] for p in SEASONAL[s][:4])
    coms = (ctx.get("commitments") or [])[:3]
    parts = []
    if any(w in t for w in ("beef", "meat", "burger", "steak", "lamb", "protein")):
        parts.append("Beef and lamb have the biggest footprint per kg. Beans, lentils or tofu give the same protein "
                     "for a fraction of the emissions" + ("." if diet in ("vegan", "vegetarian") else
                                                          "; chicken is a smaller step down."))
    if any(w in t for w in ("milk", "cheese", "dairy", "yogurt")) and diet != "vegan":
        parts.append("Plant milks (oat, soy) usually have a lower footprint than dairy milk. "
                     "For cheese, a smaller pack of something you'll finish beats a big one that goes to waste.")
    if any(w in t for w in ("bag", "plastic", "packag", "waste")):
        parts.append("Bring reusable bags, pick loose produce over pre-wrapped, and buy bulk staples in your own jars if your store allows it.")
    if any(w in t for w in ("fruit", "veg", "produce", "season", "local")) or not parts:
        parts.append(f"It's {s}, so look for {produce}. In-season produce travels less and skips cold storage.")
    if coms:
        parts.append("Don't forget your commitments: " + "; ".join(f"{c['alternative']} instead of {c['item'].title()}" for c in coms) + ".")
    return "\n\n".join(parts)
