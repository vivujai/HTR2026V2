"""Quick Activity Log: free text -> category + details -> CO2 saved -> XP (EcoQuest method).

CO2 saved, as in the reference:
- transportation: (car 0.25 kg/km - alternative mode kg/km) x distance_km
- food: 1.8 kg for a plant-based meal instead of a meat one
- energy: 0.05 kg per hour of phantom power avoided
- shopping: 0.5 kg (reusable bag, secondhand, ...)
Always at least 0.1 kg and at most 10 kg per log, so one entry can't be gamed.
"""
from __future__ import annotations

import re

from .. import ai, game_mechanics as gm

CATEGORIES = ("transportation", "food", "energy", "shopping")
CAR_KG_PER_KM = 0.25
ALT_KG_PER_KM = {"bus": 0.05, "bicycle": 0.0, "walk": 0.0, "train": 0.04, "carpool": 0.125}
MIN_CO2, MAX_CO2 = 0.1, 10.0

PROMPT = """Classify this eco-friendly action a user did today: "{text}"
category: one of {cats}.
For transportation give mode (one of {modes}) and distance_km. For food give is_plant_based (true/false).
For energy give hours of device/phantom power avoided. Be conservative.
Also write a short past-tense summary (max 8 words).
Return JSON: {{"category": str, "summary": str, "mode": str|null, "distance_km": number|null,
"is_plant_based": bool|null, "hours": number|null}}"""


def estimate(text: str) -> dict:
    data = ai.claude_json(PROMPT.format(text=text.replace('"', "'"), cats=list(CATEGORIES), modes=list(ALT_KG_PER_KM)))
    if not isinstance(data, dict) or data.get("category") not in CATEGORIES:
        data = _rules(text)
    cat = data["category"]
    co2 = min(max(co2_saved(cat, data), MIN_CO2), MAX_CO2)
    return {
        "text": (data.get("summary") or text).strip()[:120],
        "category": cat,
        "co2_kg": round(co2, 2),
        "money_saved": round(money_saved(cat, co2), 2),
        "xp": gm.xp_for_action(co2, cat),
    }


def _num(v, default: float) -> float:
    try:
        return min(max(float(v), 0), 500)
    except (TypeError, ValueError):
        return default


def co2_saved(cat: str, d: dict) -> float:
    if cat == "transportation":
        alt = ALT_KG_PER_KM.get(d.get("mode") or "bus", 0.1)
        return (CAR_KG_PER_KM - alt) * _num(d.get("distance_km"), 10)
    if cat == "food":
        return 1.8 if d.get("is_plant_based", True) else 0.0
    if cat == "energy":
        return _num(d.get("hours"), 4) * 0.05
    return 0.5


def money_saved(cat: str, co2: float) -> float:
    if cat == "transportation":
        return co2 / CAR_KG_PER_KM * 0.60  # $0.60 per km not driven
    if cat == "food":
        return 3.0  # plant-based meal vs meat meal
    if cat == "energy":
        return co2 / 0.42 * 0.13  # $0.13 per kWh at 0.42 kg/kWh
    return 0.0


def _rules(text: str) -> dict:
    t = text.lower()
    dist = re.search(r"(\d+(?:\.\d+)?)\s*(km|kilomet|mi|mile)", t)
    if re.search(r"walk|bike|biked|cycl|bus|train|transit|carpool|instead of driving", t):
        km = float(dist.group(1)) * (1 if dist and dist.group(2).startswith("k") else 1.60934) if dist else 10
        mode = next((m for k, m in (("walk", "walk"), ("bik", "bicycle"), ("cycl", "bicycle"), ("train", "train"),
                                    ("carpool", "carpool")) if k in t), "bus")
        return {"category": "transportation", "mode": mode, "distance_km": km}
    if re.search(r"unplug|lights? off|turned off|cold wash|air.?dr|shorter shower", t):
        hrs = re.search(r"(\d+(?:\.\d+)?)\s*(h|hour)", t)
        return {"category": "energy", "hours": float(hrs.group(1)) if hrs else 4}
    if re.search(r"vegan|vegetarian|plant.?based|meatless|salad|beans|tofu|leftover|compost", t):
        return {"category": "food", "is_plant_based": True}
    return {"category": "shopping"}
