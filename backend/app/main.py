from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
import time
from datetime import datetime, timezone

from fastapi import Depends, FastAPI, File, Header, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from . import ai, config, game_mechanics as gm
from .agents import activity as activity_agent
from .agents import missions as mission_agent
from .agents import receipt as receipt_agent
from .agents import shopping as shopping_agent
from .store import now_iso, store

app = FastAPI(title="EcoQuest API")
app.add_middleware(CORSMiddleware, allow_origins=[config.FRONTEND_ORIGIN], allow_methods=["*"], allow_headers=["*"])

MAX_UPLOAD_BYTES = 8 * 1024 * 1024


# ---------------- auth (simple backend-issued tokens; hobby scope) ----------------

def _hash_pw(pw: str, salt: str | None = None) -> str:
    salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", pw.encode(), salt.encode(), 200_000).hex()
    return f"{salt}${digest}"


def _check_pw(pw: str, stored: str) -> bool:
    salt = stored.split("$", 1)[0]
    return hmac.compare_digest(_hash_pw(pw, salt), stored)


TOKEN_TTL_SECONDS = 30 * 24 * 3600


def _sign(payload: str) -> str:
    return hmac.new(config.SECRET_KEY.encode(), payload.encode(), hashlib.sha256).hexdigest()


def _token(user: dict) -> str:
    # Self-contained: the token carries id + email, so a backend instance that has never
    # seen this user (serverless cold start, another instance) still accepts it.
    body = json.dumps({"id": user["id"], "email": user["email"], "exp": int(time.time()) + TOKEN_TTL_SECONDS})
    payload = base64.urlsafe_b64encode(body.encode()).decode()
    return f"{payload}.{_sign(payload)}"


def current_user(authorization: str = Header(default="")) -> dict:
    payload, _, sig = authorization.removeprefix("Bearer ").strip().partition(".")
    if not payload or not hmac.compare_digest(_sign(payload), sig):
        raise HTTPException(401, "Not signed in")
    try:
        claims = json.loads(base64.urlsafe_b64decode(payload))
    except ValueError:
        raise HTTPException(401, "Not signed in")
    if claims.get("exp", 0) < time.time():
        raise HTTPException(401, "Session expired")
    users = store.select("users", id=claims["id"])
    if users:
        return users[0]
    # Storage was reset (e.g. Vercel /tmp without Supabase): restore the account row so the
    # session survives. No password is known, so this row can't be used to log in.
    return store.insert("users", {"id": claims["id"], "email": claims["email"], "password_hash": ""})


class Credentials(BaseModel):
    email: str = Field(min_length=3, max_length=200)
    password: str = Field(min_length=6, max_length=200)


def _auth_response(user: dict) -> dict:
    return {"token": _token(user), "user": {"id": user["id"], "email": user["email"]},
            "onboarded": bool(store.select("profiles", user_id=user["id"]))}


@app.post("/auth/signup")
def signup(c: Credentials):
    email = c.email.strip().lower()
    if store.select("users", email=email):
        raise HTTPException(409, "An account with that email already exists")
    return _auth_response(store.insert("users", {"email": email, "password_hash": _hash_pw(c.password)}))


@app.post("/auth/login")
def login(c: Credentials):
    users = store.select("users", email=c.email.strip().lower())
    if not users or not _check_pw(c.password, users[0]["password_hash"]):
        raise HTTPException(401, "Wrong email or password")
    return _auth_response(users[0])


# ---------------- helpers ----------------

def _log(user_id: str, kind: str, text: str, category="other", xp=0, co2_kg=0.0, money_saved=0.0) -> dict:
    return store.insert("activities", {"user_id": user_id, "kind": kind, "text": text, "category": category,
                                       "xp": int(xp), "co2_kg": float(co2_kg), "money_saved": float(money_saved)})


def _stats(user_id: str) -> dict:
    return gm.compute_stats(store.select("activities", user_id=user_id))


@app.get("/health")
def health():
    return {"ok": True, "gemini": ai.enabled(), "climatiq": bool(config.CLIMATIQ_API_KEY),
            "supabase": bool(config.SUPABASE_URL and config.SUPABASE_SERVICE_KEY)}


@app.get("/me/stats")
def me_stats(user=Depends(current_user)):
    return _stats(user["id"])


# ---------------- missions ----------------

class Survey(BaseModel):
    answers: dict


@app.post("/missions/generate")
def generate_missions(body: Survey, user=Depends(current_user)):
    result = mission_agent.run(body.answers)
    store.delete("profiles", user_id=user["id"])
    store.insert("profiles", {"user_id": user["id"], "survey": body.answers, "footprint": result["footprint"],
                              "tier": result["tier"], "opportunities": result["opportunities"]})
    for m in store.select("missions", user_id=user["id"], status="active"):
        store.update("missions", m["id"], {"status": "replaced"})
    missions = [store.insert("missions", {**m, "user_id": user["id"], "status": "active"}) for m in result["missions"]]
    return {"footprint": result["footprint"], "tier": result["tier"],
            "opportunities": result["opportunities"], "missions": missions}


@app.get("/missions")
def list_missions(status: str | None = None, user=Depends(current_user)):
    filt = {"status": status} if status else {}
    return [m for m in store.select("missions", user_id=user["id"], **filt) if m["status"] != "replaced"]


@app.post("/missions/{mission_id}/complete")
def complete_mission(mission_id: str, user=Depends(current_user)):
    rows = store.select("missions", id=mission_id, user_id=user["id"])
    if not rows or rows[0]["status"] != "active":
        raise HTTPException(404, "Mission not found or already completed")
    m = store.update("missions", mission_id, {"status": "completed", "completed_at": now_iso()})
    _log(user["id"], "mission", m["title"], m["category"], m["xp"], m["co2_kg"], m["money_saved"])
    return {"mission": m, "stats": _stats(user["id"])}


# ---------------- quick activity log ----------------

class LogBody(BaseModel):
    text: str = Field(min_length=3, max_length=300)


@app.get("/activities")
def list_activities(user=Depends(current_user)):
    return list(reversed(store.select("activities", user_id=user["id"])))


@app.post("/activities/log")
def log_activity(body: LogBody, user=Depends(current_user)):
    est = activity_agent.estimate(body.text)
    act = _log(user["id"], "log", est["text"], est["category"], est["xp"], est["co2_kg"], est["money_saved"])
    return {"activity": act, "stats": _stats(user["id"])}


# ---------------- receipts ----------------

@app.post("/receipts/scan")
async def scan_receipt(file: UploadFile = File(...), user=Depends(current_user)):
    if not (file.content_type or "").startswith("image/") and file.content_type != "application/pdf":
        raise HTTPException(400, "Upload an image or PDF of a receipt")
    data = await file.read()
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(413, "File too large (max 8 MB)")
    result = receipt_agent.scan(data, file.content_type)
    if not result["items"]:
        raise HTTPException(422, "Couldn't find any items on that receipt")
    rec = store.insert("receipts", {"user_id": user["id"], "store": result["store"], "purchase_date": result["date"],
                                    "items": result["items"], "total_co2_kg": result["total_co2_kg"]})
    _log(user["id"], "receipt", f"Scanned {len(result['items'])} items and analyzed carbon footprint",
         "shopping", gm.RECEIPT_SCAN_XP)
    return {**rec, "xp_earned": gm.RECEIPT_SCAN_XP, "demo": result["demo"]}


@app.get("/receipts")
def list_receipts(user=Depends(current_user)):
    return list(reversed(store.select("receipts", user_id=user["id"])))


class CommitBody(BaseModel):
    item_indexes: list[int]


@app.post("/receipts/{receipt_id}/commit")
def commit_alternatives(receipt_id: str, body: CommitBody, user=Depends(current_user)):
    rows = store.select("receipts", id=receipt_id, user_id=user["id"])
    if not rows:
        raise HTTPException(404, "Receipt not found")
    items = rows[0]["items"]
    chosen = [items[i] for i in sorted(set(body.item_indexes)) if 0 <= i < len(items) and items[i].get("alternative")]
    if not chosen:
        raise HTTPException(400, "Pick at least one alternative")
    for it in chosen:
        store.insert("commitments", {"user_id": user["id"], "receipt_id": receipt_id, "item": it["name"],
                                     "alternative": it["alternative"]["name"],
                                     "co2_saved_kg": it["alternative"]["co2_saved_kg"]})
    xp = 10 * len(chosen) + (gm.COMMITMENT_BONUS_XP if len(chosen) >= gm.COMMITMENT_BONUS_MIN else 0)
    _log(user["id"], "commitment", f"Made {len(chosen)} commitments to try eco-friendly alternatives", "food", xp)
    return {"committed": len(chosen), "xp_earned": xp, "stats": _stats(user["id"])}


# ---------------- shopping assistant ----------------

class ShopBody(BaseModel):
    query: str = Field(min_length=3, max_length=300)


@app.post("/shopping/generate")
def shopping(body: ShopBody, user=Depends(current_user)):
    prof = store.select("profiles", user_id=user["id"])
    purchases = [i["name"] for r in store.select("receipts", user_id=user["id"])[-3:] for i in r["items"]]
    ctx = {"profile": prof[-1]["survey"] if prof else {},
           "commitments": store.select("commitments", user_id=user["id"])[-10:],
           "purchases": purchases[:30]}

    def events():
        items = []
        for ev in shopping_agent.stream(body.query, ctx):
            if ev["type"] == "list":
                items = ev["items"]
            yield f"data: {json.dumps(ev)}\n\n"
        _log(user["id"], "shopping", f"Generated personalized shopping list with {len(items)} sustainable items",
             "shopping", gm.SHOPPING_LIST_XP)
        yield f"data: {json.dumps({'type': 'done', 'xp_earned': gm.SHOPPING_LIST_XP})}\n\n"

    return StreamingResponse(events(), media_type="text/event-stream")


# ---------------- future impact ----------------

@app.get("/impact")
def impact(user=Depends(current_user)):
    acts = store.select("activities", user_id=user["id"])
    stats = gm.compute_stats(acts)
    breakdown: dict[str, dict] = {c: {"co2_kg": 0.0, "actions": []} for c in ("energy", "food", "shopping", "transportation")}
    for a in acts:
        cat = a["category"] if a["category"] in breakdown else ("energy" if a["category"] == "waste" else None)
        if cat and float(a["co2_kg"]) > 0:
            breakdown[cat]["co2_kg"] = round(breakdown[cat]["co2_kg"] + float(a["co2_kg"]), 2)
            breakdown[cat]["actions"].append({"text": a["text"], "co2_kg": a["co2_kg"]})
    first = min((datetime.fromisoformat(a["created_at"].replace("Z", "+00:00")) for a in acts), default=None)
    months_active = max(1.0, ((datetime.now(timezone.utc) - first).days / 30) if first else 1.0)
    monthly = stats["co2_saved_kg"] / months_active
    active = store.select("missions", user_id=user["id"], status="active")
    best_monthly = monthly + sum(float(m["co2_kg"]) for m in active) * 4  # every active mission once a week
    return {
        "stats": stats,
        "breakdown": breakdown,
        "projections": {"month": round(monthly, 1), "six_months": round(monthly * 6, 1), "year": round(monthly * 12, 1)},
        "best_case_year": round(best_monthly * 12, 1),
        "timeline": [{"month": m, "current": round(monthly * m, 1), "best": round(best_monthly * m, 1)} for m in range(13)],
    }


@app.get("/profile")
def profile(user=Depends(current_user)):
    prof = store.select("profiles", user_id=user["id"])
    return {"email": user["email"], "stats": _stats(user["id"]),
            "tier": prof[-1]["tier"] if prof else None, "footprint": prof[-1]["footprint"] if prof else None}
