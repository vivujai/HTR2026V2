"""Source of truth for XP, levels, plant stages and derived stats.

Stats are always recomputed from the activity ledger (total_xp) on read, so
they can never drift out of sync with what the user actually did.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta

LEVEL_STEP = 60

# (min_level, stage number, name)
PLANT_STAGES = [
    (1, 1, "Seed"),
    (3, 2, "Sprout"),
    (6, 3, "Seedling"),
    (9, 4, "Sapling"),
    (13, 5, "Young Tree"),
    (17, 6, "Mature Tree"),
    (21, 7, "Ancient Tree"),
]

# Base XP per category; CO2 saved adds on top.
CATEGORY_BASE_XP = {"food": 20, "transportation": 25, "shopping": 20, "energy": 15, "waste": 15, "other": 10}
XP_PER_KG = 20
MIN_XP, MAX_XP = 10, 150

RECEIPT_SCAN_XP = 30
COMMITMENT_BONUS_XP = 50
COMMITMENT_BONUS_MIN = 3
SHOPPING_LIST_XP = 25

# Equivalents shown on the profile page.
KG_CO2_PER_TREE_YEAR = 21.77
KG_CO2_PER_MILE = 0.404
KG_CO2_PER_LED_HOUR = 0.00602


def xp_for_action(co2_kg: float, category: str) -> int:
    base = CATEGORY_BASE_XP.get(category, CATEGORY_BASE_XP["other"])
    return int(max(MIN_XP, min(MAX_XP, round(base + max(co2_kg, 0) * XP_PER_KG))))


def xp_to_next(level: int) -> int:
    """XP needed to go from `level` to `level + 1` (L1->L2 = 120, L3->L4 = 240)."""
    return (level + 1) * LEVEL_STEP


def xp_at_level_start(level: int) -> int:
    return sum(xp_to_next(lv) for lv in range(1, level))


def level_from_xp(total_xp: int) -> int:
    level = 1
    while total_xp >= xp_at_level_start(level + 1):
        level += 1
    return level


def plant_stage(level: int) -> dict:
    current = PLANT_STAGES[0]
    for stage in PLANT_STAGES:
        if level >= stage[0]:
            current = stage
    nxt = next((s for s in PLANT_STAGES if s[0] > level), None)
    return {
        "stage": current[1],
        "name": current[2],
        "next_stage_level": nxt[0] if nxt else None,
        "next_stage_name": nxt[2] if nxt else None,
    }


def streaks(activity_dates: list[date], today: date | None = None) -> tuple[int, int]:
    """(current, longest) streak of consecutive days with at least one activity."""
    today = today or date.today()
    days = sorted(set(activity_dates))
    if not days:
        return 0, 0
    longest = run = 1
    for prev, cur in zip(days, days[1:]):
        run = run + 1 if cur - prev == timedelta(days=1) else 1
        longest = max(longest, run)
    current = 0
    if days[-1] >= today - timedelta(days=1):
        current = 1
        for prev, cur in zip(reversed(days[:-1]), reversed(days[1:])):
            if cur - prev != timedelta(days=1):
                break
            current += 1
    return current, longest


def compute_stats(activities: list[dict], today: date | None = None) -> dict:
    total_xp = sum(int(a.get("xp") or 0) for a in activities)
    co2 = sum(float(a.get("co2_kg") or 0) for a in activities)
    money = sum(float(a.get("money_saved") or 0) for a in activities)
    level = level_from_xp(total_xp)
    start = xp_at_level_start(level)
    need = xp_to_next(level)
    into = total_xp - start
    stage = plant_stage(level)
    xp_until_stage = (
        xp_at_level_start(stage["next_stage_level"]) - total_xp if stage["next_stage_level"] else 0
    )
    dates = [_to_date(a["created_at"]) for a in activities if a.get("created_at")]
    current, longest = streaks(dates, today)
    return {
        "total_xp": total_xp,
        "level": level,
        "level_xp": into,
        "level_xp_needed": need,
        "level_progress": round(into / need, 4),
        "plant": {**stage, "xp_until_next_stage": xp_until_stage},
        "co2_saved_kg": round(co2, 2),
        "money_saved": round(money, 2),
        "missions_completed": sum(1 for a in activities if a.get("kind") == "mission"),
        "current_streak": current,
        "longest_streak": longest,
        "equivalents": {
            "trees_planted": round(co2 / KG_CO2_PER_TREE_YEAR, 1),
            "miles_not_driven": round(co2 / KG_CO2_PER_MILE),
            "led_hours": round(co2 / KG_CO2_PER_LED_HOUR),
        },
    }


def _to_date(value) -> date:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    return datetime.fromisoformat(str(value).replace("Z", "+00:00")).date()
