# MatchIQ — Architecture & Delivery Plan (v0, for review)

## 1. System architecture
- Modular monolith: one FastAPI app, one PostgreSQL DB, one React SPA. Microservices would add ops cost with no benefit at this scale.
- Backend layers per module: `api` (routers + Pydantic schemas) → `services` (business logic) → `repositories` (SQLAlchemy 2.x queries) → DB.
- `core/` holds shared concerns: config (pydantic-settings from env vars), DB session, errors, logging, pagination.
- `football/` and `cricket/` are independent packages; they never import each other, only `core/` and `shared/` (people, teams, venues, data sources).
- Shared tables mean every endpoint that takes a person, team or venue id checks it belongs to
  its own sport (a footballer's id is "not found" under `/cricket`); `tests/test_sport_separation.py`
  loads one match of each sport and requests every such endpoint across sports.
- The frontend mirrors this: `features/cricket` and `features/football` never import each other,
  each sport has its own hooks (`api/cricketHooks.ts`, `api/footballHooks.ts`), and shared folders
  (`components`, `lib`, `pages`) import neither sport — enforced by `src/architecture.test.ts`.
- Ingestion is offline: CLI jobs (`python -m ingest.cricsheet ...`) load raw files → Pandas clean/validate → bulk insert. The API only reads.
- ML lives in `ml/`: training scripts write versioned model files + metrics; the API loads a model and serves predictions labelled "statistical estimate".
- AI assistant: backend endpoint calls the Claude API with a fixed set of read-only tools (e.g. `get_player_stats`, `compare_players`) — never raw SQL from the model; answers cite the dataset they came from.
- Migrations with Alembic; Docker Compose for local Postgres.

## 2. Folder structure
- `backend/app/{core,shared,football,cricket,ml,assistant}/` — each sport has `models.py, schemas.py, repository.py, service.py, router.py`.
- `backend/ingest/{football,cricket}/` — one loader per source; `backend/alembic/`; `backend/tests/{unit,integration,fixtures}/`.
- `frontend/src/{api,components,features/football,features/cricket,features/compare,features/assistant,pages,hooks,types}/`.
- `data/raw/` (gitignored downloads), `data/sample/` (small, clearly-fake demo files), `docs/` (ADRs, data licences, API notes).
- Root: `docker-compose.yml`, `.env.example`, `README.md`, `.github/workflows/ci.yml`.

## 3. Database ER design (normalized, 3NF)
- Shared: `data_source` (name, licence, url, kind = sample|historical|live), `person`, `team`, `venue`, `country`.
- Every fact row carries `data_source_id` so the UI can always show provenance.
- Football: `competition` → `season` → `fb_match` (home/away team, venue, date) → `fb_lineup`, `fb_event` (type, minute, x/y, player, xG), `fb_player_match_stats`.
- Cricket: `cr_competition` → `cr_match` (format: Test/ODI/T20, toss, result) → `cr_innings` → `cr_delivery` (over, ball, batter, bowler, runs, extras, wicket_kind).
- Aggregates (career batting/bowling, per-90 football) as SQL views or materialized views, not duplicated tables.
- Key constraints: unique (source, external_id) on every imported entity, so re-imports are idempotent.

## 4. API endpoint plan (REST, `/api/v1`)
- Shared: `GET /health`, `GET /sources`, `GET /teams/{id}`, `GET /players/search?q=&sport=`.
- Football: `/football/competitions`, `/football/matches?season=&team=`, `/football/matches/{id}` (+`/events`), `/football/players/{id}/stats`, `/football/compare?ids=`.
- Cricket: `/cricket/matches?format=&team=`, `/cricket/matches/{id}/scorecard`, `/cricket/players/{id}/batting|bowling`, `/cricket/compare?ids=`.
- ML: `POST /ml/{sport}/predict` (validated input), `GET /ml/models` (version, metrics, training data).
- Assistant: `POST /assistant/chat` (rate-limited).
- Conventions: pagination (`limit/offset`), RFC 7807 problem+json errors, OpenAPI docs auto-generated.

## 5. Frontend pages
- Home, Football hub, Cricket hub, Match detail (per sport), Player profile, Team profile, Compare, Predictions, Assistant, Data Sources/About.
- Reusable components: `StatCard`, `DataTable`, `PlayerSearch`, `ChartPanel` (Recharts), `SourceBadge` (sample/historical/live), `ErrorState`, `Loading`.
- Data fetching with TanStack Query; routing with React Router; types generated from the OpenAPI schema.

## 6. Data-source strategy (verify each licence before use)
- Cricket historical: Cricsheet ball-by-ball JSON (ODC-BY, attribution required) — primary source.
- Football historical: StatsBomb Open Data (free with attribution/logo terms) for events; football-data.co.uk CSVs for results.
- Live (later, optional): a free-tier API such as football-data.org or a cricket data API, behind an adapter, cached, key in env.
- No scraping of sites whose terms forbid it (e.g. FBref, ESPNcricinfo). No invented stats: sample data is synthetic and labelled.

## 7. Roadmap (each milestone = small PRs you review)
- M0 Setup: repo, Git, lint/format, Docker Postgres, CI skeleton, `.env.example`.
- M1 Backend core: config, DB, health, error handling, first migration, tests.
- M2 Cricket ingestion (Cricsheet) + match/scorecard endpoints.
- M3 Frontend shell + cricket pages + SourceBadge.
- M4 Football ingestion (StatsBomb) + endpoints + pages.
- M5 Player profiles, comparisons, charts.
- M6 ML v1 (e.g. T20 first-innings score range, football match outcome) with honest metrics.
- M7 AI assistant with tool-calling. M8 Live data adapter. M9 Deployment & hardening.

## 8. Testing strategy
- Backend: pytest unit tests for services/parsers; integration tests against a throwaway Postgres; API tests via FastAPI TestClient.
- Ingestion: golden-file tests on tiny real fixture files; validation checks (runs add up, no orphan rows).
- ML: reproducible seeds, baseline comparison, test for no data leakage across seasons.
- Frontend: Vitest + React Testing Library; a few Playwright end-to-end flows later.
- CI on every push: ruff, mypy, pytest, eslint, tsc, vitest; coverage target ~80% on services.

## 9. Deployment strategy
- Containers: backend image, frontend static build, managed Postgres.
- Free/cheap start: frontend on a static host, backend + Postgres on a PaaS (e.g. Render/Railway/Fly). Choose at M9.
- Secrets only in host env vars; CORS locked to frontend origin; HTTPS; rate limits on assistant; Alembic migrations run on deploy.

