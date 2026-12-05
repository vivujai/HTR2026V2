"""Receipt scanner: Claude (or Gemini) vision reads the receipt and proposes lower-carbon swaps.

A vision model beats plain OCR here: it handles missing $ labels, odd table layouts and
abbreviated item names. Without a key, a clearly labelled demo receipt is returned.
"""
from __future__ import annotations

from .. import ai, climate

HIGH_CO2_KG = 10.0  # EcoQuest: >= 10 kg high impact
MIN_ALT_SAVING = 0.2  # only suggest a swap that cuts at least 20%
CATEGORIES = ["beef", "lamb", "pork", "chicken", "fish", "cheese", "dairy", "eggs", "grains", "bread", "rice",
              "produce", "legumes", "snacks", "beverages", "other"]

PROMPT = f"""Read this grocery/store receipt image. For every purchased product line (skip tax, totals, discounts, payment lines):
- expand abbreviated names into a readable product name (UPPERCASE like the receipt is fine)
- price in USD as a number
- food category, one of {CATEGORIES}
- estimated weight_kg of the product
- a realistic lower-carbon alternative the shopper could buy next time at a similar store, with a one-sentence reason
- the alternative's category and weight_kg

Also return the store name and purchase date (YYYY-MM-DD) if visible.
Return JSON: {{"store": str|null, "date": str|null, "items": [{{"name": str, "price": number, "category": str,
"weight_kg": number, "alternative": {{"name": str, "category": str, "weight_kg": number, "reason": str}}}}]}}
If the image is not a receipt, return {{"items": []}}."""


def scan(image: bytes, mime_type: str) -> dict:
    data = ai.claude_json(PROMPT, image=image, mime_type=mime_type)
    if data is None:
        data = ai.gemini_json(PROMPT, image=image, mime_type=mime_type)
    demo = data is None
    if demo:
        data = DEMO_RECEIPT
    items = [i for i in (_score(x) for x in data.get("items", [])) if i]
    return {
        "store": data.get("store") or "Unknown store",
        "date": data.get("date"),
        "items": items,
        "total_co2_kg": round(sum(i["co2_kg"] for i in items), 1),
        "demo": demo,
    }


def _score(item: dict) -> dict | None:
    try:
        name = str(item["name"]).strip()[:60]
        cat = item.get("category", "other")
        # kg CO2e per kg from EcoQuest's item table, scaled by the item's weight.
        co2 = max(climate.item_kg(name, float(item.get("weight_kg") or 1.0)), 0.1)
        alt = item.get("alternative") or {}
        alt_co2 = max(climate.item_kg(str(alt.get("name", "")), float(alt.get("weight_kg") or 1.0)), 0.05)
    except (KeyError, TypeError, ValueError):
        return None
    out = {"name": name, "price": round(float(item.get("price") or 0), 2), "category": cat,
           "co2_kg": round(co2, 1), "high_impact": co2 >= HIGH_CO2_KG, "alternative": None}
    if alt.get("name") and alt_co2 <= co2 * (1 - MIN_ALT_SAVING):
        out["alternative"] = {"name": str(alt["name"])[:60], "co2_kg": round(alt_co2, 1),
                              "save_pct": round((1 - alt_co2 / co2) * 100, 1),
                              "co2_saved_kg": round(co2 - alt_co2, 2),
                              "reason": str(alt.get("reason", ""))[:240]}
    return out


DEMO_RECEIPT = {
    "store": "Demo Market (add ANTHROPIC_API_KEY to read real receipts)",
    "date": None,
    "items": [
        {"name": "KRAFT DRESSING", "price": 3.49, "category": "other", "weight_kg": 0.45,
         "alternative": {"name": "Annie's Organic Dressing", "category": "other", "weight_kg": 0.34,
                         "reason": "Smaller bottle and organic ingredients lower the footprint per serving."}},
        {"name": "D&W PICKLES WHOLE", "price": 6.49, "category": "produce", "weight_kg": 1.0,
         "alternative": {"name": "Local Farm Pickles", "category": "produce", "weight_kg": 0.75,
                         "reason": "Buying locally sourced pickles reduces transport emissions and supports local farmers."}},
        {"name": "ALOUETTE CHEESE", "price": 6.99, "category": "cheese", "weight_kg": 0.65,
         "alternative": {"name": "Feta Cheese (locally sourced)", "category": "cheese", "weight_kg": 0.5,
                         "reason": "Locally produced dairy cuts transport emissions, and a smaller pack means less waste."}},
        {"name": "ON WATER CRACKERS", "price": 3.99, "category": "grains", "weight_kg": 1.4,
         "alternative": {"name": "Whole Wheat Crackers", "category": "grains", "weight_kg": 1.0,
                         "reason": "Whole wheat crackers usually come from more efficient farming and less processing."}},
        {"name": "GROUND BEEF 1LB", "price": 5.99, "category": "beef", "weight_kg": 0.45,
         "alternative": {"name": "Black Beans (dry, 1 lb)", "category": "legumes", "weight_kg": 0.45,
                         "reason": "Beans give similar protein for a tiny fraction of beef's emissions."}},
        {"name": "HONEY WHEAT BREAD", "price": 2.99, "category": "bread", "weight_kg": 0.6,
         "alternative": {"name": "Sprouted Grain Bread", "category": "bread", "weight_kg": 0.45,
                         "reason": "Less processed and often baked regionally."}},
    ],
}
