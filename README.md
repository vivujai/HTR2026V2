# GreenQuest

A gamified sustainability app: grow a digital plant by taking real-world green-actions.
Hackathon project inspired by EcoQuest.

- **Onboarding survey** (17 questions) → LangGraph workflow builds 8-12 personalized missions
- **Dashboard**: XP level bar, 7-stage plant, active/completed missions, Quick Activity Log
- **Receipt Scanner**: Gemini Vision reads a receipt, scores each item's CO2, suggests swaps; commit to swaps for bonus XP
- **AI Shopping Assistant**: a Gemini chatbot for sustainable swaps, grounded in your profile, commitments and the season; plus a ReAct-style LangGraph agent that builds a list from your commitments and what's in season
- **Future Impact**: category breakdown, 1/6/12-month projections, timeline, downloadable share card
- **Profile**: totals, equivalents (trees, miles not driven, LED hours), streaks
- **Friends**: add a friend by email; once they accept, you see each other's profile, name, email and score
- **Leaderboard**: you and your accepted friends, ranked by total XP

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
| Agents | LangGraph + Gemini (`gemini-3.5-flash-lite` by default) |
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
