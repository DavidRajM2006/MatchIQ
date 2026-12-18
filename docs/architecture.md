# Architecture

MatchIQ is a modular monolith: one FastAPI application, one PostgreSQL database and one React
website. The reasons are in [ADR 0001](adr/0001-modular-monolith.md).

## Backend (`backend/app`)

| Package | Responsibility |
|---|---|
| `core` | Settings, database sessions, errors (RFC 7807), pagination, health checks |
| `shared` | Entities both sports use: people, teams, venues, data sources |
| `cricket` | Cricsheet import, scorecards, analytics, T20 prediction models (`ml`) |
| `football` | StatsBomb import, match detail, xG, analytics, tables |
| `live` | Live score provider client, saved responses and update pacing |
| `assistant` | Claude tool loop, read-only statistics tools, rate limiting |

Requests go from router to service to database. Pydantic schemas define the API and are kept
separate from the ORM models, so the database can change without silently changing the API.

**Rules enforced by tests**
- `cricket` and `football` never import each other, and `core` and `live` import neither
  (`tests/test_architecture.py`).
- Shared tables mean ids are shared too, so every endpoint checks that a person, team or venue
  belongs to its own sport (`tests/test_sport_separation.py`).

## Frontend (`frontend/src`)

`features/cricket`, `features/football` and `features/assistant` hold the pages. Shared folders
(`components`, `lib`, `pages`) import neither sport, which `architecture.test.ts` checks. TanStack
Query handles loading, caching and errors; API types are generated from the OpenAPI schema. Pages
with charts are loaded only when opened.

## Data

- **Provenance:** every imported match points to a `data_source` row with its licence and
  attribution, which the website shows.
- **Identity:** people and venues are keyed by the source's own ids, never by name.
- **Safe imports:** importing again skips unchanged matches and replaces corrected ones. A football match is
  rejected if its events do not add up to the official score.
 " " - **Summary tables:** per-innings cricket figures and per-match football player figures are stored
  once, so careers and leaderboards stay fast over millions of deliveries and events.
- **Live data stays apart:** it never reaches the statistics, the models or the assistant.

## Testing

Unit and API tests run on in-memory SQLite, so they need no setup. CI also runs the migrations up,
down and up again on PostgreSQL, plus linting, strict type checks and the website's tests and build.
Test matches are invented, except for one attributed Cricsheet file.

## Not included

There is no hosted version or deployment configuration. Hosting MatchIQ publicly needs the licence
precautions in [data-sources.md](data-sources.md).
