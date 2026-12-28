# Training Assistant

## North Star

Every training day starts with one place that answers four questions - how recovered am I, what should I actually do today, is my calendar in sync with Garmin, and are my race goals and weekly load moving the right way - with guidance that adapts to a real week, not an idealized plan. The athlete's data stays his: it leaves this box only through his own model gateway, the service binds to loopback, and anyone but him on the tailnet is refused.

## Why I Built This

I built Training Assistant while training for a Half Ironman in June.
My schedule is unpredictable week to week, so static training plans kept breaking.

My real training data lived in multiple places, and the daily decision was still manual.
I needed an AI coach that could adapt guidance to real life, not an idealized plan.

I wanted one place that answers:

- How recovered am I today?
- What workout should I actually do today?
- Is my calendar in sync with what Garmin shows on watch/Connect?
- Are my race goals and weekly load moving in the right direction?

This project turns raw metrics into daily coaching context I can act on quickly.

## What It Does For Me

- Pulls daily readiness signals (sleep, HRV, body battery, load) into one dashboard
- Shows plan calendar plus workout detail popovers on each day
- Lets me compare planned vs completed work and spot drift early
- Provides trend analysis and coaching interpretation of the data
- Adapts day-by-day recommendations when my calendar or energy changes
- Supports on-demand Garmin refresh when I open/refresh the app
- Syncs completed Peloton workouts into Garmin so they appear in the same training history

## Why It's Valuable

- Less context switching: one app instead of bouncing between Garmin pages
- Better day-of decisions: readiness + plan + races shown together
- Fewer sync surprises: refresh endpoint helps pull latest Garmin daily data
- More consistency: plan adherence and trend views show what needs attention
- Training guidance matches my actual life constraints, not generic one-size-fits-all plans

## The Coach (Personality + Behavior)

This app includes a streaming AI coach (`/api/v1/chat`) that is intentionally
configured to act like a practical endurance coach, not a generic chatbot.

Model/runtime:

- Default model: `claude-sonnet-4-6` (`COACH_MODEL` in API config)
- Tool-use loop with live token streaming (SSE)
- Uses DB-backed tools for activities, readiness, load, races, plan adherence,
  biometrics, and active alerts
- Uses long-term PG vector memory for retrieval, while the chat panel loads
  recent history in pages (so the UI stays usable without losing memory depth)

Coaching methodology:

- Informed by Matt Wilpers-style principles: periodization, purpose-driven
  sessions, recovery as real training data, and race-specific balance
- Context checks include phase (`base/build/peak/taper/race_week`), A-race
  countdown, acute:chronic load, discipline split, recovery signals, and
  recent biometrics

Personality/tone rules:

- Direct, concise, conversational
- Numbers over vague language
- Short phone-friendly output (no markdown tables)
- No guilt for missed sessions; restructure instead
- No medical advice
- Suggest changes first, then wait for athlete confirmation before applying

Briefing behavior:

- Daily briefing is short, structured, and A-race-focused
- Separates headline, readiness summary, workout recommendation, and alerts
- Produces structured recommendation-change payloads when workout edits are warranted

## Recommendation Pipeline

When the coach suggests a plan change, it creates a structured intent
(`create_plan_change_intent`). The athlete can approve or reject via chat or
UI buttons. On approval, the change is applied to the `planned_workouts` table
and synced back to Garmin Connect. The UI shows Approve / Reject / Request
Changes buttons on pending recommendations.

## Coach Memory

The coach has long-term memory via PG vector embeddings. Key conversation
insights are automatically extracted and stored. On each new message, relevant
memories are retrieved via semantic search and injected into the system prompt.
This means the coach learns about the athlete over time — injury history,
preferences, patterns.

## Assistant-Owned Plan Generation

In assistant mode (`PLAN_OWNERSHIP_MODE=assistant`), the coach can generate a
full rolling training plan via the `build_assistant_plan` tool. Generated
workouts are synced to Garmin Connect. The plan respects race dates,
periodization phase, current load, and recovery state.

## Screenshots

All screenshots below are sanitized/redacted sample views (no personal metrics,
race details, or API secrets).

![Dashboard (redacted sample)](docs/images/dashboard-redacted.png)
![Plan Calendar + Workout Details (redacted sample)](docs/images/plan-redacted.png)
![Analysis (redacted sample)](docs/images/analysis-redacted.png)

## Architecture

- `api/`: FastAPI backend with analytics, planning, briefings, and Garmin sync bridges
- `web/`: React + Vite frontend for dashboard, calendar, races, and chat
- `deploy/`: macOS LaunchAgent scripts for local service management

The Garmin migration contract is documented in
[`docs/superpowers/contracts/garmin-sync-contract.md`](docs/superpowers/contracts/garmin-sync-contract.md).

## Requirements

- Python 3.12+
- `uv` (API dependency management)
- Node.js 20+ and npm
- PostgreSQL

## Garmin and Peloton Integration

Training Assistant owns the Garmin-backed tables through Alembic migrations and
runs the Garmin and Peloton worker from `api/scripts/`. The integration covers
activities, recovery summaries, biometrics, calendar races, assistant-owned
workouts, activity details, gear, and Peloton imports.

First-time setup:

```bash
cd api
cp .env.example .env
uv sync --group dev
uv run alembic upgrade head
# Copy the authenticated Garmin token store as described in
# docs/superpowers/runbooks/garmin-cutover.md.
uv run python scripts/verify_garmin_schema.py
```

Manual sync commands:

```bash
cd api
./scripts/run_garmin_sync.sh
uv run python scripts/garmin_sync.py --daily-only --days-back 2
uv run python scripts/garmin_sync.py --calendar-only
uv run python scripts/garmin_sync.py --peloton --days-back 7
```

The scheduled worker is defined by `deploy/com.training.garmin-sync.plist`.
Keep it disabled until the cutover runbook records parity and rollback evidence.

## Quick Start

1. API setup:

```bash
cd api
cp .env.example .env
uv sync --group dev
uv run alembic upgrade head
uv run uvicorn src.main:app --host 127.0.0.1 --port 8001 --reload
```

2. Web setup (new terminal):

```bash
cd web
npm install
npm run dev -- --host 127.0.0.1 --port 4100
```

3. Open `http://127.0.0.1:4100`

The web app proxies `/api` requests to `http://127.0.0.1:8001`.

## Refresh + Garmin Sync

- Dashboard refresh endpoint: `POST /api/v1/dashboard/refresh`
- On-demand refresh calls the Training Assistant-owned Garmin worker
- Refresh cadence is controlled by `GARMIN_REFRESH_MIN_INTERVAL_SECONDS`
- Refresh backfill window is controlled by `GARMIN_REFRESH_DAYS_BACK` (default `1`)
- The scheduled worker runs Garmin ingestion and Peloton import from the API environment

## Assistant-Owned Plan Mode

If you want the agent (not Garmin adaptive planning) to own your training plan:

- Set `PLAN_OWNERSHIP_MODE=assistant` in `api/.env`
- Delete/pause Garmin adaptive training plan in Garmin Connect
- Use `POST /api/v1/plan/assistant/generate` to build a rolling plan
- The app will keep ingesting Garmin activities, recovery metrics, and races; generic Garmin calendar workouts are skipped so the assistant remains the plan owner

Behavior in this mode:

- Plan views and adherence are scoped to assistant-generated workouts
- Agent can generate and refresh upcoming workouts, then sync near-term sessions back to Garmin
- Daily/weekly monitoring still uses Garmin and Peloton-combined completion data

## Privacy and Secrets

- `.env` files are gitignored; use `api/.env.example` as a template
- Do not commit personal API keys or personal workout exports
- Public screenshots in this repo are intentionally redacted

## Development Commands

API smoke tests (DB-light):

```bash
cd api
uv run pytest -q tests/test_health.py tests/test_dashboard_routes.py::test_dashboard_refresh
```

Full API tests (requires populated DB/tables):

```bash
cd api
uv run pytest -q
```

Web production build:

```bash
cd web
npm run build
```

Restart API service (picks up .env changes):

```bash
# Restart API service (picks up .env changes)
launchctl kickstart -k gui/$(id -u)/com.training.api
```

## Local Service Scripts (macOS)

- Restart services: `./deploy/restart_training_assistant.sh`
- Check status: `./deploy/status_training_assistant.sh`

## Contributing

See `CONTRIBUTING.md`.

## License

MIT (`LICENSE`).
