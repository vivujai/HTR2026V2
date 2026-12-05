"""CO2 numbers: Climatiq when a key is set, a built-in estimator otherwise (or on any API error)."""
from __future__ import annotations

import logging

import httpx

from . import config

log = logging.getLogger(__name__)

CLIMATIQ_URL = "https://api.climatiq.io/data/v1/estimate"
CAR_ACTIVITY = "passenger_vehicle-vehicle_type_car-fuel_source_na-engine_size_na-vehicle_age_na-vehicle_weight_na"

# Fallback factors, kg CO2e (EcoQuest reference values).
KG_PER_CAR_MILE = 0.404
KG_PER_KWH = 0.42
KM_PER_MILE = 1.60934

# Receipt items: kg CO2e per kg of product, matched on the item name (EcoQuest's fallback table).
ITEM_FACTORS = [
    (("beef", "steak", "burger", "lamb"), 27.0),
    (("cheese", "feta"), 13.5),
    (("pork", "bacon", "ham"), 12.0),
    (("chicken", "poultry"), 6.9),
    (("fish", "salmon", "tuna"), 6.0),
    (("egg",), 4.8),
    (("milk",), 3.2),
    (("rice",), 2.7),
    (("bean", "lentil"), 0.9),
    (("banana", "apple", "orange", "berry", "fruit"), 0.7),
    (("vegetable", "carrot", "broccoli", "lettuce", "spinach"), 0.4),
]
DEFAULT_ITEM_FACTOR = 2.0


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


def item_factor(name: str) -> float:
    n = name.lower()
    return next((f for words, f in ITEM_FACTORS if any(w in n for w in words)), DEFAULT_ITEM_FACTOR)


def item_kg(name: str, weight_kg: float) -> float:
    return round(item_factor(name) * weight_kg, 3)


# ---- Monthly baseline from the onboarding survey (EcoQuest method) --------
# Commute: round trip x 20 work days a month. Flights: yearly flying, as the reference adds it.
# Food: monthly diet estimate. Climatiq is used for commute and flights when a key is set.

COMMUTE_MILES = {"under_5": 3, "5_15": 10, "15_30": 22, "over_30": 40}
COMMUTE_KG_PER_MILE = {"drive_alone": 0.404, "carpool": 0.202, "public": 0.14,
                       "bike": 0, "walk": 0, "home": 0, "mix": 0.25}
COMMUTE_ACTIVITY = {"drive_alone": CAR_ACTIVITY, "carpool": CAR_ACTIVITY, "mix": CAR_ACTIVITY,
                    "public": "passenger_train-route_type_commuter_rail"}
FLIGHT_ACTIVITY = "passenger_flight-route_type_domestic-aircraft_type_na-distance_na-class_na-rf_included"
FLIGHT_MILES = {"never": 0, "1_2": 2000, "3_5": 5000, "6_10": 10000, "10_plus": 15000}
FLIGHT_KG = {"never": 0, "1_2": 400, "3_5": 1000, "6_10": 2000, "10_plus": 3000}
DIET_KG_MONTH = {"meat_most": 250, "meat_several": 180, "meat_occasional": 120,
                 "pescatarian": 90, "vegetarian": 60, "vegan": 40}


def commute_month_kg(mode: str, miles: float) -> float:
    rate = COMMUTE_KG_PER_MILE.get(mode, 0.25)
    if not rate:
        return 0.0
    km = miles * KM_PER_MILE * 2 * 20
    kg = _climatiq(COMMUTE_ACTIVITY[mode], {"distance": km, "distance_unit": "km"}, region="US") \
        if mode in COMMUTE_ACTIVITY else None
    if kg is not None and mode == "carpool":
        kg /= 2  # shared car, same split as the fallback rate
    return kg if kg is not None else rate * miles * 2 * 20


def flights_kg(freq: str) -> float:
    miles = FLIGHT_MILES.get(freq, 0)
    if not miles:
        return 0.0
    kg = _climatiq(FLIGHT_ACTIVITY, {"distance": miles * KM_PER_MILE, "distance_unit": "km", "passengers": 1})
    return kg if kg is not None else FLIGHT_KG.get(freq, 0)


def survey_footprint(s: dict) -> dict:
    """Monthly baseline kg CO2e: commute + flights (transportation) and diet (food)."""
    miles = COMMUTE_MILES.get(s.get("commute_distance"), 0)
    transport = commute_month_kg(s.get("commute_mode") or "", miles) + flights_kg(s.get("flights") or "never")
    food = DIET_KG_MONTH.get(s.get("diet"), 150) if s.get("diet") else 0
    out = {"transportation": round(transport, 2), "food": round(food, 2)}
    out["total"] = round(sum(out.values()), 2)
    return out
