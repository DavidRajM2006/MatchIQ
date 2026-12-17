# ADR 0001 — Modular monolith with layered sport modules

Status: accepted (2026-12-17)

## Context
MatchIQ covers two sports that share very little domain logic (a cricket delivery and a
football event have nothing in common) but share infrastructure (config, DB, errors, people,
teams, data provenance). It is built by one developer who is learning.

## Decision
- One FastAPI process, one PostgreSQL database, one React app.
- `app/core` = infrastructure, `app/shared` = cross-sport entities, `app/cricket` and
  `app/football` = independent modules that may import `core`/`shared` but never each other.
- Inside a module: router → service → repository → ORM model. Pydantic schemas are the API
  contract and are kept separate from ORM models.
- Boundaries are enforced by `tests/test_architecture.py`, not just by convention.

## Consequences
- Simple to run, test and deploy; no network calls between services.
- A sport module could be extracted into its own service later because it has no
  dependency on the other sport.
- Layering adds a few small files per feature; that is accepted for the clarity it gives.
