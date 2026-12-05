from __future__ import annotations

import base64
import hashlib
import hmac
import json
import logging
import secrets
import time
from datetime import datetime, timedelta, timezone
from typing import Literal

from fastapi import Depends, FastAPI, File, Header, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel, Field

from . import ai, config, game_mechanics as gm
from .agents import activity as activity_agent
from .agents import missions as mission_agent
from .agents import receipt as receipt_agent
from .agents import shopping as shopping_agent
from .store import now_iso, store

app = FastAPI(title="GreenQuest API")
log = logging.getLogger("greenquest")


@app.exception_handler(Exception)
async def unhandled(request: Request, exc: Exception):
    # One short line: Vercel truncates full tracebacks, which hid the real cause (e.g. a Supabase error).
    log.error("%s %s failed: %s: %s", request.method, request.url.path, type(exc).__name__, str(exc)[:500])
    return JSONResponse({"detail": "Server error"}, status_code=500)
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
    # EcoQuest: committing earns a bonus only once 3+ swaps are chosen.
    xp = gm.COMMITMENT_BONUS_XP if len(chosen) >= gm.COMMITMENT_BONUS_MIN else 0
    _log(user["id"], "commitment", f"Made {len(chosen)} commitments to try eco-friendly alternatives", "food", xp)
    return {"committed": len(chosen), "xp_earned": xp, "stats": _stats(user["id"])}


# ---------------- shopping assistant ----------------

class ShopBody(BaseModel):
    query: str = Field(min_length=3, max_length=300)


def _shop_context(user_id: str) -> dict:
    prof = store.select("profiles", user_id=user_id)
    purchases = [i["name"] for r in store.select("receipts", user_id=user_id)[-3:] for i in r["items"]]
    return {"profile": prof[-1]["survey"] if prof else {},
            "commitments": store.select("commitments", user_id=user_id)[-10:],
            "purchases": purchases[:30]}


class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=2000)


class ChatBody(BaseModel):
    messages: list[ChatMessage] = Field(min_length=1, max_length=30)


@app.post("/shopping/chat")
def shopping_chat(body: ChatBody, user=Depends(current_user)):
    msgs = [m.model_dump() for m in body.messages]
    if msgs[0]["role"] != "user" or msgs[-1]["role"] != "user" or any(
            a["role"] == b["role"] for a, b in zip(msgs, msgs[1:])):
        raise HTTPException(422, "Messages must alternate user/assistant, starting and ending with the user")
    ctx = _shop_context(user["id"])

    def events():
        for ev in shopping_agent.chat(msgs, ctx):
            yield f"data: {json.dumps(ev)}\n\n"

    return StreamingResponse(events(), media_type="text/event-stream")


@app.post("/shopping/generate")
def shopping(body: ShopBody, user=Depends(current_user)):
    ctx = _shop_context(user["id"])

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

IMPACT_CATEGORIES = ("transportation", "food", "shopping", "energy")
DEFAULT_SHARE = {"transportation": 40, "food": 35, "shopping": 15, "energy": 10}


@app.get("/impact")
def impact(user=Depends(current_user)):
    """EcoQuest projections: pace = CO2 saved in the last 30 days (min 1 kg);
    best case adds every active mission done weekly (x4 a month)."""
    acts = store.select("activities", user_id=user["id"])
    stats = gm.compute_stats(acts)
    cutoff = datetime.now(timezone.utc) - timedelta(days=30)
    recent = sum(float(a["co2_kg"] or 0) for a in acts if _when(a["created_at"]) >= cutoff)
    monthly = max(recent, 1.0)
    active = store.select("missions", user_id=user["id"], status="active")
    best_monthly = monthly + sum(float(m["co2_kg"]) for m in active) * 4

    totals = {c: 0.0 for c in IMPACT_CATEGORIES}
    grouped: dict[str, dict[str, dict]] = {c: {} for c in IMPACT_CATEGORIES}
    for a in acts:
        co2 = float(a["co2_kg"] or 0)
        if co2 <= 0:
            continue
        cat = a["category"] if a["category"] in totals else "energy"  # reference's fallback bucket
        totals[cat] += co2
        g = grouped[cat].setdefault(a["text"], {"text": a["text"], "co2_kg": 0.0, "count": 0})
        g["co2_kg"] += co2
        g["count"] += 1
    lifetime = sum(totals.values())
    breakdown = {}
    for c in IMPACT_CATEGORIES:
        top = sorted(grouped[c].values(), key=lambda x: x["co2_kg"], reverse=True)[:5]
        breakdown[c] = {
            "co2_kg": round(totals[c], 1),
            "percentage": round(totals[c] / lifetime * 100) if lifetime else DEFAULT_SHARE[c],
            "actions": [{**x, "co2_kg": round(x["co2_kg"], 1)} for x in top],
        }
    return {
        "stats": stats,
        "breakdown": breakdown,
        "monthly_pace_kg": round(monthly, 1),
        "projections": {"month": round(monthly, 1), "six_months": round(monthly * 6, 1), "year": round(monthly * 12, 1)},
        "best_case_year": round(best_monthly * 12, 1),
        "suggestions": sorted(active, key=lambda m: float(m["co2_kg"]), reverse=True)[:3],
        "timeline": [{"month": m, "current": round(monthly * m, 1), "best": round(best_monthly * m, 1)} for m in range(13)],
    }


def _when(value: str) -> datetime:
    d = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def _display_name(user: dict) -> str:
    return user.get("name") or user["email"].split("@")[0]


def _profile(user: dict) -> dict:
    prof = store.select("profiles", user_id=user["id"])
    return {"id": user["id"], "email": user["email"], "name": _display_name(user), "stats": _stats(user["id"]),
            "tier": prof[-1]["tier"] if prof else None, "footprint": prof[-1]["footprint"] if prof else None}


@app.get("/profile")
def profile(user=Depends(current_user)):
    return _profile(user)


class NameBody(BaseModel):
    name: str = Field(min_length=1, max_length=60)


@app.patch("/profile")
def update_profile(body: NameBody, user=Depends(current_user)):
    return _profile(store.update("users", user["id"], {"name": body.name.strip()}) or user)


# ---------------- friends ----------------
# Request/accept flow keyed by the email typed in, so the sender learns nothing about whether an
# account exists, and nobody's data is visible until they accept.

def _friendship_rows(user: dict) -> list[dict]:
    rows = {r["id"]: r for r in store.select("friendships", requester_id=user["id"])}
    rows.update({r["id"]: r for r in store.select("friendships", addressee_email=user["email"])})
    return list(rows.values())


def _other_id(row: dict, user: dict) -> str | None:
    return row["addressee_id"] if row["requester_id"] == user["id"] else row["requester_id"]


def _user(user_id: str | None) -> dict | None:
    rows = store.select("users", id=user_id) if user_id else []
    return rows[0] if rows else None


def _friend_card(u: dict) -> dict:
    s = _stats(u["id"])
    return {"id": u["id"], "name": _display_name(u), "email": u["email"], "level": s["level"], "total_xp": s["total_xp"]}


class FriendRequest(BaseModel):
    email: str = Field(min_length=3, max_length=200)


@app.post("/friends/request")
def request_friend(body: FriendRequest, user=Depends(current_user)):
    email = body.email.strip().lower()
    if "@" not in email:
        raise HTTPException(422, "Enter a valid email address")
    if email == user["email"]:
        raise HTTPException(400, "That's your own email")
    msg = f"Request sent to {email}. If they have a GreenQuest account, they'll see it on their Friends page."
    for r in _friendship_rows(user):
        if r["requester_id"] == user["id"]:
            if r["addressee_email"] == email:
                return {"message": msg}
            continue
        other = _user(r["requester_id"])
        if other and other["email"] == email:
            if r["status"] == "accepted":
                return {"message": f"You and {_display_name(other)} are already friends"}
            # They already asked us: accept theirs instead of opening a second request.
            store.update("friendships", r["id"], {"status": "accepted", "addressee_id": user["id"]})
            return {"message": f"You and {_display_name(other)} are now friends"}
    store.insert("friendships", {"requester_id": user["id"], "addressee_email": email, "status": "pending"})
    return {"message": msg}


@app.get("/friends")
def list_friends(user=Depends(current_user)):
    friends, incoming, outgoing = [], [], []
    for r in _friendship_rows(user):
        if r["status"] == "accepted":
            other = _user(_other_id(r, user))
            if other:
                friends.append({**_friend_card(other), "friendship_id": r["id"]})
        elif r["requester_id"] == user["id"]:
            outgoing.append({"id": r["id"], "email": r["addressee_email"], "created_at": r["created_at"]})
        else:
            other = _user(r["requester_id"])
            if other:
                incoming.append({"id": r["id"], "name": _display_name(other), "email": other["email"],
                                 "created_at": r["created_at"]})
    friends.sort(key=lambda f: f["total_xp"], reverse=True)
    return {"friends": friends, "incoming": incoming, "outgoing": outgoing}


@app.post("/friends/{friendship_id}/accept")
def accept_friend(friendship_id: str, user=Depends(current_user)):
    rows = store.select("friendships", id=friendship_id, addressee_email=user["email"], status="pending")
    if not rows:
        raise HTTPException(404, "Friend request not found")
    store.update("friendships", friendship_id, {"status": "accepted", "addressee_id": user["id"]})
    return list_friends(user)


@app.delete("/friends/{friendship_id}")
def remove_friend(friendship_id: str, user=Depends(current_user)):
    """Decline an incoming request, cancel an outgoing one, or unfriend."""
    if not any(r["id"] == friendship_id for r in _friendship_rows(user)):
        raise HTTPException(404, "Friend not found")
    store.delete("friendships", id=friendship_id)
    return list_friends(user)


@app.get("/friends/{friend_id}/profile")
def friend_profile(friend_id: str, user=Depends(current_user)):
    for r in _friendship_rows(user):
        if r["status"] == "accepted" and _other_id(r, user) == friend_id:
            other = _user(friend_id)
            if other:
                return _profile(other)
    raise HTTPException(404, "Friend not found")


@app.get("/leaderboard")
def leaderboard(user=Depends(current_user)):
    """You and your accepted friends, ranked by XP. Shows only what friends already see."""
    rows = [{**_friend_card(user), "me": True}] + [
        {k: f[k] for k in ("id", "name", "email", "level", "total_xp")} | {"me": False}
        for f in list_friends(user)["friends"]]
    rows.sort(key=lambda r: (-r["total_xp"], not r["me"]))
    return [{**r, "rank": i + 1} for i, r in enumerate(rows)]
