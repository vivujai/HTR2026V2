# GreenQuest (hobby rebuild)

A gamified sustainability app: grow a digital plant by taking real-world eco-actions.
Personal hobby project, inspired by the EcoQuest hackathon demo and styled after the ethy app look. Not affiliated with either team.

- **Onboarding survey** (17 questions) → LangGraph workflow builds 8-12 personalized missions
- **Dashboard**: XP level bar, 7-stage plant, active/completed missions, Quick Activity Log
- **Receipt Scanner**: Claude (or Gemini) vision reads a receipt, scores each item's CO2, suggests swaps; commit to swaps for bonus XP
- **AI Shopping Assistant**: a Claude chatbot for sustainable swaps, grounded in your profile, commitments and the season; plus a ReAct-style LangGraph agent that builds a list from your commitments and what's in season
- **Future Impact**: category breakdown, 1/6/12-month projections, timeline, downloadable share card
- **Profile**: totals, equivalents (trees, miles not driven, LED hours), streaks

## How the numbers work (EcoQuest method)

- **Baseline** (monthly kg CO2e): commute miles x 2 x 20 work days x mode rate (drive 0.404, carpool 0.202, transit 0.14, mix 0.25 kg/mile),
  plus flights (400 to 3,000 kg by frequency) and diet (40 to 250 kg). Climatiq is used for commute and flights when a key is set.
- **Tier**: time, awareness, current habits and ambition each vote Beginner / Intermediate / Expert.
- **Top opportunities**: per-category scores from the survey; the top 3 above zero.
- **Activity CO2**: transport (0.25 kg/km car minus the mode used) x km, plant-based meal 1.8 kg, energy 0.05 kg/hour, shopping 0.5 kg; 0.1 to 10 kg per log.
- **Activity XP**: 10 + 5 per kg (max 40) + category bonus (transport 10, others 5), capped at 50.
- **Mission XP**: easy 10-20, medium 30-50, hard 60-100.
- **Levels**: level L needs L x 60 more XP. Plant stages at levels 1, 3, 5, 8, 11, 16, 21 (Seed to Forest Guardian).
- **Receipts**: item kg CO2e per kg by name (beef 27, cheese 13.5, ...) x weight; swaps shown only if 20%+ lower. Scan 50 XP, 3+ commitments 50 XP.
- **Future Impact**: pace = CO2 saved in the last 30 days (min 1 kg); best case adds each active mission 4x a month.

## Stack

| Layer | Tech |
|---|---|
| Frontend | Next.js (App Router) + Tailwind CSS |
| Backend | FastAPI |
| Data | Supabase (Postgres), or a local JSON file when not configured |
| Agents | LangGraph + Claude (`claude-opus-5-5` by default) or Gemini (`gemini-2.5-flash`) |
| Emission factors | Climatiq API, with a built-in estimator fallback |

Every external service is optional. With no keys, the app runs end to end on local storage,
a mission library, a demo receipt and a scripted shopping agent and chatbot, so you can try it before signing up for anything.

## Run it

```bash
# backend
cd backend
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # add keys if you have them
python -m uvicorn app.main:app --reload --port 8000

# frontend (new terminal)
cd frontend
npm install
npm run dev            # http://localhost:3000
```

The frontend calls `/api/*` and Next.js proxies it to `BACKEND_URL` (default `http://localhost:8000`).

## Deploy on Vercel

Two Vercel projects from this repo:

1. **Backend**: root directory `backend`, framework FastAPI (entrypoint `app/main.py`). Set `SECRET_KEY`, plus any API keys.
2. **Frontend**: root directory `frontend`, framework Next.js. Set `BACKEND_URL` to the backend's production URL.

Without Supabase the backend stores data in `/tmp`, which Vercel wipes whenever the function goes cold,
so accounts and progress disappear after a while. Add `SUPABASE_URL` and `SUPABASE_SERVICE_KEY` to keep them.

### Keys (`backend/.env`)

- `ANTHROPIC_API_KEY`: from the Claude Console (platform.claude.com). Turns on the Claude shopping chatbot, Claude receipt reading and the Claude shopping-list agent. `ANTHROPIC_MODEL` overrides the model (default `claude-opus-5-5`). Without it, the chatbot answers with a rule-based stand-in and the scanner shows a demo receipt.
- `GEMINI_API_KEY`: from Google AI Studio. Turns on real mission generation, receipt reading, activity parsing and the shopping agent.
- `CLIMATIQ_API_KEY`: from climatiq.io. Used for commute, car-trip and electricity emissions.
- `SUPABASE_URL` + `SUPABASE_SERVICE_KEY`: run `supabase/schema.sql` in the SQL editor first. Without these, data lives in `backend/local_db.json`.
- `SECRET_KEY`: any long random string; signs login tokens.

Never commit `.env`.

## How it works

### Mission generation
`POST /missions/generate` runs `backend/app/agents/missions.py`:

1. **Calculate CO2**: annual footprint per category from the survey (Climatiq for commute, estimator fallback).
2. **Classify profile**: Beginner / Intermediate / Expert from awareness, habits and time budget.
3. **Identify opportunities**: top 3 impact categories (energy is pushed down when the user can't control it, e.g. dorms).
4. **Generate missions**: Gemini returns ~10 missions; without a key, a built-in library is used.
5. **Validate**: every mission is sanitized (lengths, ranges, categories), deduplicated and filtered for diet
   (a vegan never gets meat or dairy advice), topped up to at least 8, capped at 12. XP is always recomputed server-side.

### XP and plant stages
`backend/app/game_mechanics.py` is the source of truth.

- XP = category base + 20 × kg CO2 saved, clamped to 10-150.
- Going from level L to L+1 costs (L + 1) × 60 XP (L1→L2 = 120, L3→L4 = 240).
- Plant stage from level: Seed (L1-2), Sprout (L3-5), Seedling (L6-8), Sapling (L9-12), Young Tree (L13-16), Mature Tree (L17-20), Ancient Tree (L21+).
- Stats are recomputed from the activity ledger on every read, so they can't drift.
- Receipt scan +30 XP; 10 XP per committed swap, +50 bonus at 3+; shopping list +25 XP.

## Tests

```bash
cd backend && python -m pytest -q
```

Covers the XP curve, plant stages, stats, streaks, and a full API flow (signup → survey → missions → log → receipt → commitments → shopping stream → impact → profile) with no external keys.

## Notes

- Auth is a simple backend-issued token (hobby scope), not Supabase Auth.
- Illustrations are emoji and hand-drawn SVGs; no third-party art is bundled.
