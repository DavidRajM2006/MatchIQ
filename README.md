# MatchIQ

Football and cricket analytics platform: statistics, player/team comparison, visualisation,
ML-based statistical estimates and an AI analytics assistant.

- Architecture & roadmap: [docs/architecture.md](docs/architecture.md)
- Decisions: [docs/adr/](docs/adr/)
- Data sources & policy: [docs/data-sources.md](docs/data-sources.md)
- How cricket statistics are calculated: [docs/cricket-statistics.md](docs/cricket-statistics.md)
- Live scores (setup, update frequency, limits): [docs/live-scores.md](docs/live-scores.md)
- T20 prediction models (method, accuracy, limits): [docs/cricket-predictions.md](docs/cricket-predictions.md)

## Status
| Milestone | State |
|---|---|
| M0 Project setup | done |
| M1 Backend core (config, DB, errors, health, `/sources`, migrations, tests) | done |
| M2 Cricket ingestion (Cricsheet) + match/scorecard endpoints | done |
| M3 Frontend shell + cricket match list & scorecard pages | done |
| M5 Cricket analytics: players, leaderboards, comparisons, head-to-head, charts | done |
| M5b Cricket teams, venues, partnerships & fall of wickets | done |
| M6 (cricket) T20 predictions: projected total & chase win probability | done |
| M4 Football ingestion (StatsBomb) + match pages | done |
| M4b Football players, leaderboards, comparison, teams, tournaments; cricket names, T20I & fielding | done |
| M7 AI assistant ("Ask MatchIQ", Claude API with read-only statistics tools) | done |
| M4c Football: every StatsBomb detail (all events, managers, formations, 360), all 80 seasons, league tables | done |
| M8 Live scores for both sports (Highlightly, kept apart from the statistics) | done |

## Quick start (after the one-time setup below)
Open Docker Desktop, then double-click `start.cmd` in the repo folder (or run `.\start.cmd` in a terminal).
It starts the database, the API (http://localhost:8000/docs) and the website
(http://localhost:5173) and opens the browser. Close the two new windows to stop.

## Backend — local setup (Windows, Git Bash)
Requires Python 3.12–3.13 (3.15 is too new for some dependencies).

```bash
cd backend
py -3.13 -m venv .venv
.venv/Scripts/python -m pip install -e ".[dev]"
cp ../.env.example .env          # then edit values
```

Database: either `docker compose up -d` from the repo root (needs Docker Desktop), or install
PostgreSQL locally and set `DATABASE_URL` in `backend/.env`.

```bash
.venv/Scripts/alembic upgrade head          # create tables
.venv/Scripts/uvicorn app.main:app --reload # http://localhost:8000/docs
```

## Frontend — local setup
Requires Node.js 22+. With the backend running on port 8000:

```bash
cd frontend
npm install
npm run dev        # http://localhost:5173 (Vite forwards /api to the backend)
```

Other scripts: `npm test`, `npm run lint`, `npm run typecheck`, `npm run build`.
After changing the API, regenerate the TypeScript types with `npm run gen:api` (backend must be running).

## Importing cricket data
Download a JSON zip from https://cricsheet.org/downloads/ into `data/raw/` (gitignored), then:

```bash
.venv/Scripts/python -m app.cricket.ingest ../data/raw/t20s_json.zip          # whole archive
.venv/Scripts/python -m app.cricket.ingest ../data/raw/ipl_json.zip --limit 20
```

Re-running is safe: unchanged matches are skipped, corrected ones (higher `meta.revision`) replaced.

Then add Cricsheet's player register (unique names and other names, so "Rohit Sharma" finds RG Sharma):

```bash
.venv/Scripts/python -m app.cricket.ingest.register          # downloads people.csv & names.csv
```

## Importing football data
StatsBomb Open Data is free but under its own user agreement (see `docs/data-sources.md`):
register at https://www.statsbomb.com/resource-centre first, and never commit the files.

```bash
.venv/Scripts/python -m app.football.ingest list                                # competitions & season ids
.venv/Scripts/python -m app.football.ingest download --season 43/106 --season 55/282
.venv/Scripts/python -m app.football.ingest download --all                      # every season, ~16 GB
.venv/Scripts/python -m app.football.ingest import                              # everything downloaded
```

Files go to `data/raw/statsbomb/` (gitignored); downloads resume (run again to retry failed files),
and re-imports skip unchanged matches. 360 files are downloaded for the matches that have them.
Importing all 80 seasons takes a few hours.
After upgrading MatchIQ, add `--force` to rebuild every match with the new code.
Each match's score is recomputed from its events and the match is rejected if they disagree.

## AI assistant (optional)
The "Ask AI" page needs a Claude API account (Claude Console, separate from claude.ai).
Sign in on this computer with `ant auth login`, or put `ANTHROPIC_API_KEY=...` in
`backend/.env`, then restart the backend. Limits, costs and privacy: [docs/assistant.md](docs/assistant.md).

## Live scores (optional)
Put a free Highlightly key in `backend/.env` as `HIGHLIGHTLY_API_KEY=...` and restart the backend.
Details: [docs/live-scores.md](docs/live-scores.md).

## Checks (same as CI)
```bash
.venv/Scripts/ruff check . && .venv/Scripts/ruff format --check .
.venv/Scripts/mypy app tests
.venv/Scripts/python -m pytest -q
```

## API so far
- `GET /api/v1/health` — process is up
- `GET /api/v1/health/db` — database reachable (503 otherwise)
- `GET /api/v1/sources[?kind=sample|historical|live]` — datasets used, with licence & attribution
- `GET /api/v1/sources/{slug}`
- `GET /api/v1/cricket/matches` — filters: `match_type`, `gender`, `team_id`, `season`, `date_from`, `date_to`; paginated (`limit` ≤ 100, `offset`)
- `GET /api/v1/cricket/matches/{id}` — teams, toss, result, squads, data source
- `GET /api/v1/cricket/matches/{id}/scorecard` — batting & bowling cards derived from ball-by-ball data
- `GET /api/v1/cricket/teams?gender=&q=`
- `GET /api/v1/cricket/seasons?match_type=&gender=`
- `GET /api/v1/cricket/players?q=` — player search
- `GET /api/v1/cricket/players/{id}` — career batting & bowling per format (filters: `match_type`, `gender`, `season`, `team_id`)
- `GET /api/v1/cricket/players/{id}/innings` — most recent innings (form)
- `GET /api/v1/cricket/leaders/batting|bowling` — `sort`, `min_innings`, `limit` + the same filters
- `GET /api/v1/cricket/teams/{id}/head-to-head?opponent_id=&match_type=`
- `GET /api/v1/cricket/matches/{id}/progression` — runs & wickets per over (charts)
- `GET /api/v1/cricket/teams/{id}?match_type=` — results per format, frequent opponents, top players
- `GET /api/v1/cricket/venues?q=` and `GET /api/v1/cricket/venues/{id}?match_type=` — ground scoring & results
- Scorecards include `partnerships` and `fall_of_wickets`; leaderboards also accept `venue_id`
- `GET /api/v1/cricket/predictions/model` — model card: training data, hold-out accuracy, limitations
- `GET /api/v1/cricket/predictions/first-innings?balls=&runs=&wickets=&recent_runs=&recent_wickets=&gender=`
- `GET /api/v1/cricket/predictions/chase?target=&runs=&balls=&wickets=&gender=`
- `GET /api/v1/cricket/matches/{id}/predictions` — over-by-over replay for eligible T20 matches

- `GET /api/v1/football/competitions` — competitions and seasons with match counts and whether each season is complete
- `GET /api/v1/football/matches` — filters: `competition_id`, `season_id`, `team_id`, `gender`; paginated
- `GET /api/v1/football/matches/{id}` — result, managers, formations, referee, team stats, timeline (goals, cards, substitutions), lineups with every position change and card
- `GET /api/v1/football/matches/{id}/shots` — shots with location, xG and freeze frame (shot map, xG timeline)
- `GET /api/v1/football/matches/{id}/events?type=&team_id=&period=` — every event with all its StatsBomb fields; paginated (event explorer, can be turned off)
- `GET /api/v1/football/matches/{id}/events/{idx}/360` — StatsBomb 360 frame: visible area and player positions
- `GET /api/v1/football/teams?gender=&q=` and `GET /api/v1/football/teams/{id}?season_id=` — record, xG for/against, matches, top players
- `GET /api/v1/football/players?q=` — search by known or full name
- `GET /api/v1/football/players/{id}` and `/players/{id}/shots` — totals, per-90, by competition, matches; shot map (filters: `competition_id`, `season_id`, `team_id`)
- `GET /api/v1/football/leaders?sort=&min_minutes=` — goals, assists, xG, per-90 rates… (same filters)
- `GET /api/v1/football/seasons/{id}` — tournament or league: tables, knockout rounds, top players, whether the season is complete
- `GET /api/v1/cricket/live?day=yesterday|today|tomorrow` and `GET /api/v1/football/live?day=` — live scores for one UTC day, for MatchIQ's own website only (503 without a key)
- `POST /api/v1/assistant/chat` — AI assistant; body `{"messages": [{"role": "user", "content": "..."}]}`, answer streamed as server-sent events; `GET /api/v1/assistant/status`
- Cricket: `match_type=T20I` for T20 internationals (`T20` = all T20s); player profiles include `fielding`; search matches other names

All errors use `application/problem+json` (RFC 7807).
