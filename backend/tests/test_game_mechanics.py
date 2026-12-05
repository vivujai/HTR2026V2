from datetime import date

from app import game_mechanics as gm


def test_level_curve_matches_demo():
    assert gm.xp_to_next(1) == 120
    assert gm.xp_to_next(3) == 240
    assert gm.level_from_xp(0) == 1
    assert gm.level_from_xp(119) == 1
    assert gm.level_from_xp(120) == 2
    assert gm.level_from_xp(300) == 3


def test_plant_stages():
    assert gm.plant_stage(1)["name"] == "Seed"
    assert gm.plant_stage(2)["stage"] == 1
    assert gm.plant_stage(3)["name"] == "Sprout"
    assert gm.plant_stage(20)["stage"] == 6
    assert gm.plant_stage(21)["stage"] == 7
    assert gm.plant_stage(40)["next_stage_name"] is None


def test_stats_recomputed_from_ledger():
    acts = [
        {"xp": 391, "co2_kg": 8.2, "money_saved": 7.92, "kind": "mission", "created_at": "2026-02-12T10:00:00"},
    ]
    s = gm.compute_stats(acts, today=date(2026, 2, 12))
    assert s["level"] == 3 and s["plant"]["name"] == "Sprout"
    assert s["level_xp"] == 91 and s["level_xp_needed"] == 240
    assert s["equivalents"] == {"trees_planted": 0.4, "miles_not_driven": 20, "led_hours": 1367}
    assert s["current_streak"] == 1


def test_new_user_needs_300_xp_for_sprout():
    assert gm.compute_stats([])["plant"]["xp_until_next_stage"] == 300


def test_xp_scales_and_clamps():
    assert gm.xp_for_action(3, "food") == 30
    assert gm.xp_for_action(0, "energy") == 15
    assert gm.xp_for_action(100, "food") == gm.MAX_XP


def test_streaks():
    d = [date(2026, 1, 1), date(2026, 1, 2), date(2026, 1, 3), date(2026, 1, 10), date(2026, 1, 11)]
    assert gm.streaks(d, today=date(2026, 1, 11)) == (2, 3)
    assert gm.streaks(d, today=date(2026, 1, 20)) == (0, 3)


def test_ecoquest_calculations():
    from app import climate
    from app.agents import activity

    fp = climate.survey_footprint({"commute_mode": "carpool", "commute_distance": "5_15", "flights": "1_2", "diet": "meat_most"})
    assert fp == {"transportation": 480.8, "food": 250, "total": 730.8}  # 0.202*10*2*20 + 400, diet 250
    walk = activity.estimate("I walked 2 miles instead of driving")
    assert walk["co2_kg"] == 0.8 and walk["xp"] == 24  # 0.25 kg/km * 3.2 km; 10 + 4 + 10
    assert activity.estimate("had a vegan lunch")["co2_kg"] == 1.8
    assert gm.mission_xp("hard", 0.5) == 62 and gm.mission_xp("easy", 9, suggested=80) == 20
