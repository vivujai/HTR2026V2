"""CO2 numbers: Climatiq when a key is set, a built-in estimator otherwise (or on any API error)."""
from __future__ import annotations

import logging

import httpx

from . import config

log = logging.getLogger(__name__)

CLIMATIQ_URL = "https://api.climatiq.io/data/v1/estimate"
CAR_ACTIVITY = "passenger_vehicle-vehicle_type_car-fuel_source_na-engine_size_na-vehicle_age_na-vehicle_weight_na"
ELECTRICITY_ACTIVITY = "electricity-supply_grid-source_residual_mix"

# Fallback factors, kg CO2e.
KG_PER_CAR_MILE = 0.404
KG_PER_BUS_MILE = 0.18
KG_PER_KWH = 0.39
KG_PER_FLIGHT = 250.0  # average one-way short/medium-haul flight
# kg CO2e per kg of food (Poore & Nemecek style averages)
FOOD_KG_PER_KG = {
    "beef": 60, "lamb": 24, "cheese": 21, "chocolate": 19, "coffee": 17, "pork": 7, "chicken": 6,
    "fish": 5, "eggs": 4.5, "rice": 4, "milk": 3, "dairy": 3, "snacks": 2.5, "bread": 1.4,
    "grains": 1.4, "beverages": 1.0, "produce": 0.9, "legumes": 0.9, "plant_milk": 0.9, "other": 2.0,
}


def _climatiq(activity_id: str, parameters: dict, region: str | None = None) -> float | None:
    if not config.CLIMATIQ_API_KEY:
        return None
    factor = {"activity_id": activity_id, "data_version": config.CLIMATIQ_DATA_VERSION}
    if region:
        factor["region"] = region
    try:
        r = httpx.post(
            CLIMATIQ_URL,
            headers={"Authorization": f"Bearer {config.CLIMATIQ_API_KEY}"},
            json={"emission_factor": factor, "parameters": parameters},
            timeout=10,
        )
        r.raise_for_status()
        return float(r.json()["co2e"])
    except Exception as e:  # network, auth, unknown factor: fall back quietly
        log.warning("Climatiq failed (%s); using estimator", e)
        return None


def car_kg(miles: float) -> float:
    kg = _climatiq(CAR_ACTIVITY, {"distance": miles, "distance_unit": "mi"})
    return round(kg if kg is not None else miles * KG_PER_CAR_MILE, 3)


def electricity_kg(kwh: float) -> float:
    kg = _climatiq(ELECTRICITY_ACTIVITY, {"energy": kwh, "energy_unit": "kWh"}, region="US")
    return round(kg if kg is not None else kwh * KG_PER_KWH, 3)


def food_kg(category: str, weight_kg: float) -> float:
    return round(FOOD_KG_PER_KG.get(category, FOOD_KG_PER_KG["other"]) * weight_kg, 3)


# ---- Annual footprint from the onboarding survey -------------------------

DIET_KG = {"meat_most": 3300, "meat_several": 2500, "meat_occasional": 1900,
           "pescatarian": 1700, "vegetarian": 1400, "vegan": 1100}
EAT_OUT_EXTRA = {"daily": 600, "4_6_week": 400, "2_3_week": 250, "weekly": 120, "monthly": 50, "rarely": 0}
CLOTHING_KG = {"monthly": 600, "2_3_months": 350, "few_year": 200, "1_2_year": 100, "rarely": 50}
NONFOOD_EXTRA = {"online": 300, "big_box": 250, "local": 150, "thrift": 60, "mix": 200}
HOUSING_KG = {"house": 4000, "apartment": 2500, "dorm": 1500, "shared": 1800, "family": 2500}
ENERGY_CONTROL = {"full": 1.0, "some": 0.8, "limited": 0.6, "none": 0.5}
COMMUTE_FACTOR = {"drive_alone": KG_PER_CAR_MILE, "carpool": KG_PER_CAR_MILE / 2.5, "public": KG_PER_BUS_MILE,
                  "bike": 0, "walk": 0, "home": 0, "mix": 0.15}
COMMUTE_MILES = {"under_5": 3, "5_15": 10, "15_30": 22, "over_30": 40}
FLIGHTS = {"never": 0, "1_2": 1.5, "3_5": 4, "6_10": 8, "10_plus": 12}


def survey_footprint(s: dict) -> dict:
    """Annual kg CO2e per category. Commute goes through Climatiq when available."""
    miles_year = COMMUTE_MILES.get(s.get("commute_distance"), 10) * 2 * 230
    mode = s.get("commute_mode", "drive_alone")
    if mode in ("drive_alone", "carpool"):
        commute = car_kg(miles_year) / (2.5 if mode == "carpool" else 1)
    else:
        commute = miles_year * COMMUTE_FACTOR.get(mode, 0.15)
    transport = commute + FLIGHTS.get(s.get("flights"), 0) * 2 * KG_PER_FLIGHT
    food = DIET_KG.get(s.get("diet"), 2500) + EAT_OUT_EXTRA.get(s.get("eat_out"), 120)
    shopping = CLOTHING_KG.get(s.get("clothing"), 200) + NONFOOD_EXTRA.get(s.get("nonfood_where"), 200)
    if s.get("need_something") == "buy_new":
        shopping *= 1.2
    energy = HOUSING_KG.get(s.get("housing"), 2500) * ENERGY_CONTROL.get(s.get("energy_control"), 0.8)
    out = {k: round(v) for k, v in
           {"transportation": transport, "food": food, "shopping": shopping, "energy": energy}.items()}
    out["total"] = sum(out.values())
    return out
