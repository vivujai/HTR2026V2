"""Quick Activity Log: free text -> category + quantity -> CO2 saved (Climatiq tool) -> XP."""
from __future__ import annotations

import re

from .. import ai, climate, game_mechanics as gm

KINDS = {
    "car_miles_avoided": "transportation",   # walked/biked/bus instead of driving; quantity = miles
    "kwh_saved": "energy",                    # unplugged, lights off, cold wash; quantity = kWh
    "plant_based_meal": "food",               # quantity = meals
    "food_waste_avoided_kg": "food",          # quantity = kg
    "secondhand_item": "shopping",            # quantity = items
    "reusable_item": "waste",                 # bottle, bag, cup; quantity = uses
}

PROMPT = """Classify this eco-friendly action a user did today: "{text}"
Pick the closest kind from {kinds} and estimate the quantity in that kind's unit
(car_miles_avoided: miles, kwh_saved: kWh, plant_based_meal: meals, food_waste_avoided_kg: kg,
secondhand_item: items, reusable_item: uses). Be conservative. Also write a short past-tense summary (max 8 words).
Return JSON: {{"kind": str, "quantity": number, "summary": str, "money_saved": number}}"""


def estimate(text: str) -> dict:
    data = ai.gemini_json(PROMPT.format(text=text.replace('"', "'"), kinds=list(KINDS)))
    if not isinstance(data, dict) or data.get("kind") not in KINDS:
        data = _rules(text)
    kind = data["kind"]
    qty = min(max(float(data.get("quantity") or 1), 0.01), 100)
    co2 = _co2(kind, qty)
    cat = KINDS[kind]
    return {
        "text": (data.get("summary") or text).strip()[:120],
        "category": cat,
        "co2_kg": round(co2, 2),
        "money_saved": round(min(max(float(data.get("money_saved") or 0), 0), 50), 2),
        "xp": gm.xp_for_action(co2, cat),
    }


def _co2(kind: str, qty: float) -> float:
    if kind == "car_miles_avoided":
        return climate.car_kg(qty)
    if kind == "kwh_saved":
        return climate.electricity_kg(qty)
    if kind == "plant_based_meal":
        return qty * 1.0
    if kind == "food_waste_avoided_kg":
        return qty * 2.5
    if kind == "secondhand_item":
        return qty * 5.0
    return qty * 0.08


def _rules(text: str) -> dict:
    t = text.lower()
    miles = re.search(r"(\d+(?:\.\d+)?)\s*(mi|mile)", t)
    if re.search(r"walk|bike|biked|cycl|bus|train|transit|carpool|instead of driving", t):
        q = float(miles.group(1)) if miles else 1.5
        return {"kind": "car_miles_avoided", "quantity": q, "money_saved": round(q * 0.2, 2)}
    if re.search(r"unplug|lights? off|turned off|cold wash|air.?dr|shorter shower", t):
        return {"kind": "kwh_saved", "quantity": 0.15, "money_saved": 0.02}
    if re.search(r"vegan|vegetarian|plant.?based|meatless|salad|beans|tofu", t):
        return {"kind": "plant_based_meal", "quantity": 1, "money_saved": 1}
    if re.search(r"leftover|compost|food waste", t):
        return {"kind": "food_waste_avoided_kg", "quantity": 0.3, "money_saved": 2}
    if re.search(r"thrift|secondhand|second.hand|used|repair|fixed|mended", t):
        return {"kind": "secondhand_item", "quantity": 1, "money_saved": 5}
    return {"kind": "reusable_item", "quantity": 1, "money_saved": 0}
