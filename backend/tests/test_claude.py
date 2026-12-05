"""Claude integration: the chatbot and receipt scanner must fall back to the stand-ins when there is
no ANTHROPIC_API_KEY or the API fails. No real API calls are made here."""
import json
import os
import tempfile
import uuid
from types import SimpleNamespace

os.environ.setdefault("LOCAL_DB_PATH", os.path.join(tempfile.mkdtemp(), "db.json"))
for k in ("ANTHROPIC_API_KEY", "GEMINI_API_KEY"):
    os.environ[k] = ""

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app import ai, config  # noqa: E402
from app.agents import receipt  # noqa: E402
from app.main import app  # noqa: E402

c = TestClient(app)


@pytest.fixture
def h():
    r = c.post("/auth/signup", json={"email": f"{uuid.uuid4().hex[:8]}@example.com", "password": "secret123"})
    return {"Authorization": f"Bearer {r.json()['token']}"}


@pytest.fixture
def with_key(monkeypatch):
    monkeypatch.setattr(config, "ANTHROPIC_API_KEY", "test-key")
    monkeypatch.setattr(ai, "_claude", None)


def chat(h, text="What can I swap for beef?"):
    with c.stream("POST", "/shopping/chat", json={"messages": [{"role": "user", "content": text}]}, headers=h) as s:
        assert s.status_code == 200
        events = [json.loads(line[6:]) for line in s.iter_lines() if line.startswith("data: ")]
    return "".join(e["text"] for e in events if e["type"] == "text"), events[-1]


def test_chat_standin_without_key(h):
    text, done = chat(h)
    assert done == {"type": "done", "mode": "standin"}
    assert "Beans" in text


def test_chat_uses_claude_with_key(h, with_key, monkeypatch):
    seen = {}

    def fake_stream(system, messages):
        seen.update(system=system, messages=messages)
        yield from ["Try ", "lentils."]

    monkeypatch.setattr(ai, "claude_stream", fake_stream)
    text, done = chat(h)
    assert (text, done["mode"]) == ("Try lentils.", "claude")
    assert "in-season produce" in seen["system"] and seen["messages"][-1]["role"] == "user"


def test_chat_falls_back_when_claude_errors(h, with_key, monkeypatch):
    def broken(system, messages):
        raise RuntimeError("API down")
        yield  # pragma: no cover

    monkeypatch.setattr(ai, "claude_stream", broken)
    text, done = chat(h)
    assert done["mode"] == "standin" and "Beans" in text


def test_chat_rejects_bad_history(h):
    msgs = [{"role": "assistant", "content": "hi"}]
    assert c.post("/shopping/chat", json={"messages": msgs}, headers=h).status_code == 422
    assert c.post("/shopping/chat", json={"messages": []}, headers=h).status_code == 422


def test_receipt_demo_without_key():
    out = receipt.scan(b"fakejpeg", "image/jpeg")
    assert out["demo"] and out["items"] and set(out) == {"store", "date", "items", "total_co2_kg", "demo"}


def test_receipt_falls_back_when_claude_errors(with_key, monkeypatch):
    def boom():
        raise RuntimeError("API down")

    monkeypatch.setattr(ai, "_get_claude", boom)
    assert receipt.scan(b"fakejpeg", "image/jpeg")["demo"]


def test_receipt_reads_with_claude(with_key, monkeypatch):
    reply = {"store": "Corner Shop", "date": "2026-12-01", "items": [
        {"name": "GROUND BEEF", "price": 6.5, "category": "beef", "weight_kg": 0.5,
         "alternative": {"name": "Lentils", "category": "legumes", "weight_kg": 0.5, "reason": "Lower emissions."}}]}
    sent = {}

    def create(**kw):
        sent.update(kw)
        return SimpleNamespace(content=[SimpleNamespace(type="text", text="```json\n" + json.dumps(reply) + "\n```")])

    monkeypatch.setattr(ai, "_get_claude", lambda: SimpleNamespace(beta=SimpleNamespace(messages=SimpleNamespace(create=create))))
    out = receipt.scan(b"fakejpeg", "image/jpeg")
    assert not out["demo"] and out["store"] == "Corner Shop"
    assert out["items"][0]["alternative"]["name"] == "Lentils"
    assert sent["messages"][0]["content"][0]["type"] == "image"
    # Formats Claude can't read skip straight to the fallback.
    assert receipt.scan(b"x", "image/heic")["demo"]
