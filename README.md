# MatchIQ

Football and cricket analytics platform: statistics, player/team comparison, visualisation,
ML-based statistical estimates and an AI analytics assistant.

- Architecture & roadmap: [docs/architecture.md](docs/architecture.md)
- Decisions: [docs/adr/](docs/adr/)
- Data sources & policy: [docs/data-sources.md](docs/data-sources.md)

## Status
| Milestone | State |
|---|---|
| M0 Project setup | done |
| M1 Backend core (config, DB, errors, health, `/sources`, migrations, tests) | done |
| M2 Cricket ingestion (Cricsheet) + endpoints | next |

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

All errors use `application/problem+json` (RFC 7807).
