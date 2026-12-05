"""Sessions must survive the backend losing its storage (serverless cold start / another instance)."""
import base64
import json
import os
import tempfile

os.environ["LOCAL_DB_PATH"] = os.path.join(tempfile.mkdtemp(), "db.json")

from fastapi.testclient import TestClient  # noqa: E402

from app import main  # noqa: E402

c = TestClient(main.app)


def _signup(email):
    r = c.post("/auth/signup", json={"email": email, "password": "secret123"}).json()
    return r["token"], {"Authorization": f"Bearer {r['token']}"}


def test_session_survives_storage_reset():
    _, h = _signup("reset@example.com")
    main.store.data["users"].clear()  # simulate a fresh instance with empty /tmp
    r = c.get("/me/stats", headers=h)
    assert r.status_code == 200
    assert c.get("/profile", headers=h).json()["email"] == "reset@example.com"
    # the restored row has no password, so it can't be used to log in
    assert c.post("/auth/login", json={"email": "reset@example.com", "password": "anything1"}).status_code == 401


def test_tampered_and_expired_tokens_rejected():
    token, _ = _signup("tamper@example.com")
    payload, sig = token.split(".")
    claims = json.loads(base64.urlsafe_b64decode(payload))
    forged = base64.urlsafe_b64encode(json.dumps({**claims, "id": "someone-else"}).encode()).decode()
    assert c.get("/me/stats", headers={"Authorization": f"Bearer {forged}.{sig}"}).status_code == 401
    expired = base64.urlsafe_b64encode(json.dumps({**claims, "exp": 1}).encode()).decode()
    assert c.get("/me/stats", headers={"Authorization": f"Bearer {expired}.{main._sign(expired)}"}).status_code == 401
    assert c.get("/me/stats", headers={"Authorization": "Bearer garbage"}).status_code == 401


def test_unhandled_error_is_short_logged_500(caplog, monkeypatch):
    def boom(*a, **k):
        raise RuntimeError("supabase says no")

    monkeypatch.setattr(main.store, "select", boom)
    r = TestClient(main.app, raise_server_exceptions=False).post(
        "/auth/login", json={"email": "x@example.com", "password": "secret123"})
    assert r.status_code == 500 and "RuntimeError: supabase says no" in caplog.text


def test_supabase_url_pasted_with_rest_path_is_normalised(monkeypatch):
    import importlib

    from app import config

    monkeypatch.setenv("SUPABASE_URL", " https://abc.supabase.co/rest/v1/ ")
    try:
        assert importlib.reload(config).SUPABASE_URL == "https://abc.supabase.co"
    finally:
        monkeypatch.delenv("SUPABASE_URL")
        importlib.reload(config)
