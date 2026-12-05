"""End-to-end API flow with no external keys (local JSON store + fallbacks)."""
import json
import os
import tempfile

os.environ["LOCAL_DB_PATH"] = os.path.join(tempfile.mkdtemp(), "db.json")
for k in ("ANTHROPIC_API_KEY", "CLIMATIQ_API_KEY", "SUPABASE_URL", "SUPABASE_SERVICE_KEY"):
    os.environ[k] = ""

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402

c = TestClient(app)

SURVEY = {"commute_mode": "carpool", "commute_distance": "5_15", "flights": "1_2", "diet": "meat_most",
          "eat_out": "2_3_week", "cooking": "occasionally", "grocery_habits": ["convenient", "price"],
          "clothing": "few_year", "nonfood_where": "online", "need_something": "buy_new", "housing": "dorm",
          "energy_control": "none", "habits": ["none"], "awareness": "rough", "time": "15_30",
          "motivation": "environment", "achievable": "weekly"}


def auth():
    r = c.post("/auth/signup", json={"email": "test@example.com", "password": "secret123"})
    if r.status_code == 409:
        r = c.post("/auth/login", json={"email": "test@example.com", "password": "secret123"})
    return {"Authorization": f"Bearer {r.json()['token']}"}


def test_full_flow():
    h = auth()
    assert c.get("/me/stats").status_code == 401
    assert c.post("/auth/login", json={"email": "test@example.com", "password": "wrongpass"}).status_code == 401

    r = c.post("/missions/generate", json={"answers": SURVEY}, headers=h).json()
    assert 8 <= len(r["missions"]) <= 12
    assert r["tier"] == "Intermediate" and "energy" not in r["opportunities"]

    m = r["missions"][0]
    done = c.post(f"/missions/{m['id']}/complete", headers=h).json()
    assert done["stats"]["total_xp"] == m["xp"]
    assert c.post(f"/missions/{m['id']}/complete", headers=h).status_code == 404

    log = c.post("/activities/log", json={"text": "I walked 2 miles to the store instead of driving"}, headers=h).json()
    assert log["activity"]["category"] == "transportation" and log["activity"]["co2_kg"] > 0

    rec = c.post("/receipts/scan", files={"file": ("r.jpg", b"fakejpeg", "image/jpeg")}, headers=h).json()
    assert rec["demo"] and rec["xp_earned"] == 50
    idx = [i for i, it in enumerate(rec["items"]) if it["alternative"]][:3]
    com = c.post(f"/receipts/{rec['id']}/commit", json={"item_indexes": idx}, headers=h).json()
    assert com["xp_earned"] == 50

    with c.stream("POST", "/shopping/generate", json={"query": "Going to Tom Thumb"}, headers=h) as s:
        events = [json.loads(line[6:]) for line in s.iter_lines() if line.startswith("data: ")]
    assert [e["type"] for e in events][-2:] == ["list", "done"]
    assert sum(e["type"] == "thought" for e in events) >= 3
    names = [i["name"] for i in events[-2]["items"]]
    assert any("Feta" in n for n in names)  # commitments flow into the list

    imp = c.get("/impact", headers=h).json()
    assert imp["projections"]["year"] > 0 and len(imp["timeline"]) == 13
    assert c.get("/profile", headers=h).json()["stats"]["missions_completed"] == 1


def test_vegan_gets_no_meat_or_dairy_missions():
    h = auth()
    ms = c.post("/missions/generate", json={"answers": {**SURVEY, "diet": "vegan"}}, headers=h).json()["missions"]
    text = " ".join(m["title"] + m["description"] for m in ms).lower()
    assert "meat" not in text and "cheese" not in text and len(ms) >= 8
