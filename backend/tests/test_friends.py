"""Friends: request by email, accept, and only accepted friends can see each other's profile."""
import os
import tempfile

os.environ["LOCAL_DB_PATH"] = os.path.join(tempfile.mkdtemp(), "db.json")
for k in ("GEMINI_API_KEY", "CLIMATIQ_API_KEY", "SUPABASE_URL", "SUPABASE_SERVICE_KEY"):
    os.environ[k] = ""

from fastapi.testclient import TestClient  # noqa: E402

from app import main  # noqa: E402

c = TestClient(main.app)


def _user(email):
    r = c.post("/auth/signup", json={"email": email, "password": "secret123"}).json()
    return r["user"]["id"], {"Authorization": f"Bearer {r['token']}"}


def test_request_accept_and_view_profile():
    a_id, a = _user("ann@example.com")
    b_id, b = _user("ben@example.com")
    c.patch("/profile", json={"name": "Ben B"}, headers=b)
    c.post("/activities/log", json={"text": "biked 5 km to class"}, headers=b)

    assert c.post("/friends/request", json={"email": " BEN@example.com "}, headers=a).status_code == 200
    # Pending: neither side can see the other's profile yet.
    assert c.get(f"/friends/{b_id}/profile", headers=a).status_code == 404
    assert c.get(f"/friends/{a_id}/profile", headers=b).status_code == 404
    assert c.get("/friends", headers=a).json()["outgoing"][0]["email"] == "ben@example.com"
    incoming = c.get("/friends", headers=b).json()["incoming"]
    assert [i["email"] for i in incoming] == ["ann@example.com"]

    # Only the addressee can accept.
    assert c.post(f"/friends/{incoming[0]['id']}/accept", headers=a).status_code == 404
    friends = c.post(f"/friends/{incoming[0]['id']}/accept", headers=b).json()["friends"]
    assert [f["email"] for f in friends] == ["ann@example.com"]

    f = c.get("/friends", headers=a).json()["friends"][0]
    assert (f["name"], f["email"], f["level"]) == ("Ben B", "ben@example.com", 1) and f["total_xp"] > 0
    prof = c.get(f"/friends/{b_id}/profile", headers=a).json()
    assert prof["name"] == "Ben B" and prof["email"] == "ben@example.com" and prof["stats"]["total_xp"] > 0
    assert c.get(f"/friends/{a_id}/profile", headers=b).json()["email"] == "ann@example.com"

    # Unfriending removes access for both.
    c.delete(f"/friends/{f['friendship_id']}", headers=b)
    assert c.get(f"/friends/{b_id}/profile", headers=a).status_code == 404
    assert c.get("/friends", headers=b).json()["friends"] == []


def test_unknown_email_looks_the_same_as_a_real_one():
    _, a = _user("cat@example.com")
    _user("dan@example.com")
    real = c.post("/friends/request", json={"email": "dan@example.com"}, headers=a).json()["message"]
    fake = c.post("/friends/request", json={"email": "nobody@example.com"}, headers=a).json()["message"]
    assert real.replace("dan", "X") == fake.replace("nobody", "X")
    assert c.post("/friends/request", json={"email": "cat@example.com"}, headers=a).status_code == 400
    assert c.post("/friends/request", json={"email": "not-an-email"}, headers=a).status_code == 422


def test_request_to_unregistered_email_shows_up_after_signup():
    _, a = _user("eve@example.com")
    c.post("/friends/request", json={"email": "late@example.com"}, headers=a)
    _, late = _user("late@example.com")
    assert c.get("/friends", headers=late).json()["incoming"][0]["email"] == "eve@example.com"


def test_mutual_requests_become_friends_without_duplicates():
    _, f = _user("fay@example.com")
    _, g = _user("gus@example.com")
    c.post("/friends/request", json={"email": "gus@example.com"}, headers=f)
    assert "now friends" in c.post("/friends/request", json={"email": "fay@example.com"}, headers=g).json()["message"]
    assert "already friends" in c.post("/friends/request", json={"email": "fay@example.com"}, headers=g).json()["message"]
    for h in (f, g):
        lst = c.get("/friends", headers=h).json()
        assert len(lst["friends"]) == 1 and lst["incoming"] == [] and lst["outgoing"] == []


def test_strangers_cannot_touch_others_requests():
    _, h = _user("hal@example.com")
    _, i = _user("ivy@example.com")
    _, mallory = _user("mal@example.com")
    c.post("/friends/request", json={"email": "ivy@example.com"}, headers=h)
    req_id = c.get("/friends", headers=i).json()["incoming"][0]["id"]
    assert c.post(f"/friends/{req_id}/accept", headers=mallory).status_code == 404
    assert c.delete(f"/friends/{req_id}", headers=mallory).status_code == 404
    assert c.get("/friends", headers=i).json()["incoming"][0]["id"] == req_id


def test_leaderboard_ranks_me_with_accepted_friends_only():
    _, j = _user("jo@example.com")
    _, k = _user("kim@example.com")
    _, stranger = _user("lou@example.com")
    _, pending = _user("max@example.com")
    c.post("/activities/log", json={"text": "biked 10 km instead of driving"}, headers=k)
    c.post("/activities/log", json={"text": "biked 10 km instead of driving"}, headers=stranger)
    c.post("/friends/request", json={"email": "kim@example.com"}, headers=j)
    c.post(f"/friends/{c.get('/friends', headers=k).json()['incoming'][0]['id']}/accept", headers=k)
    c.post("/friends/request", json={"email": "max@example.com"}, headers=j)  # never accepted

    board = c.get("/leaderboard", headers=j).json()
    assert [(r["rank"], r["email"], r["me"]) for r in board] == [(1, "kim@example.com", False), (2, "jo@example.com", True)]
    assert board[0]["total_xp"] > board[1]["total_xp"] == 0
    assert [r["email"] for r in c.get("/leaderboard", headers=stranger).json()] == ["lou@example.com"]
