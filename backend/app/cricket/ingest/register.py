"""Cricsheet's people register: unique names and alternative names for players.

    python -m app.cricket.ingest.register            # download (if needed) and apply

Cricsheet's match files name players the way scorecards do ("RG Sharma"), and several
different people can share that name. The register (https://cricsheet.org/register/,
Open Data Commons Attribution License, like the match data) adds:
- people.csv `unique_name`: never shared by two people ("Rohit Sharma (2)")
- names.csv: other names a person is known by ("Rohit Sharma" for RG Sharma)
Only people already in the database are updated; nobody new is created.
"""

import argparse
import csv
import io
import logging
import sys
import urllib.request
from collections import defaultdict
from collections.abc import Iterable, Mapping
from pathlib import Path

from sqlalchemy import delete, insert, select
from sqlalchemy.orm import Session

from app.core.db import get_sessionmaker
from app.cricket.ingest.loader import get_or_create_source
from app.shared.models import Person, PersonAlias

log = logging.getLogger("app.cricket.ingest.register")

BASE_URL = "https://cricsheet.org/register/"
FILES = ("people.csv", "names.csv")
DEFAULT_DIR = Path(__file__).resolve().parents[4] / "data" / "raw" / "cricsheet_register"


def download(root: Path, refresh: bool = False) -> None:
    root.mkdir(parents=True, exist_ok=True)
    for name in FILES:
        target = root / name
        if target.is_file() and not refresh:
            continue
        req = urllib.request.Request(BASE_URL + name, headers={"User-Agent": "MatchIQ-ingest"})  # noqa: S310
        with urllib.request.urlopen(req, timeout=60) as resp:  # noqa: S310 (fixed https URL)
            body = resp.read()
        if not body.startswith(b"identifier,"):
            raise ValueError(f"{name} does not look like a Cricsheet register file")
        target.write_bytes(body)
        log.info("downloaded %s (%d bytes)", name, len(body))


def read_people(text: str) -> dict[str, str]:
    """identifier -> unique_name."""
    rows = csv.DictReader(io.StringIO(text))
    return {r["identifier"]: r["unique_name"].strip() for r in rows if r.get("unique_name")}


def read_names(text: str) -> dict[str, set[str]]:
    """identifier -> alternative names."""
    out: dict[str, set[str]] = defaultdict(set)
    for r in csv.DictReader(io.StringIO(text)):
        if r.get("identifier") and r.get("name", "").strip():
            out[r["identifier"]].add(r["name"].strip()[:200])
    return out


def apply_register(
    db: Session, unique_names: Mapping[str, str], aliases: Mapping[str, Iterable[str]]
) -> tuple[int, int]:
    """Update known Cricsheet people. Returns (people updated, aliases stored)."""
    source = get_or_create_source(db)
    people = db.scalars(select(Person).where(Person.data_source_id == source.id)).all()
    ids = [p.id for p in people]
    if ids:
        db.execute(delete(PersonAlias).where(PersonAlias.person_id.in_(ids)))
    updated = 0
    alias_rows = []
    for p in people:
        unique = unique_names.get(p.external_id)
        if unique and unique != p.unique_name:
            p.unique_name = unique[:200]
            updated += 1
        for alias in sorted(set(aliases.get(p.external_id, ())) - {p.name}):
            alias_rows.append({"person_id": p.id, "alias": alias})
    if alias_rows:
        db.execute(insert(PersonAlias), alias_rows)
    return updated, len(alias_rows)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m app.cricket.ingest.register", description=__doc__
    )
    parser.add_argument("--dir", type=Path, default=DEFAULT_DIR)
    parser.add_argument("--refresh", action="store_true", help="download again even if present")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    download(args.dir, args.refresh)
    unique_names = read_people((args.dir / "people.csv").read_text(encoding="utf-8"))
    aliases = read_names((args.dir / "names.csv").read_text(encoding="utf-8"))
    session = get_sessionmaker()()
    try:
        updated, stored = apply_register(session, unique_names, aliases)
        session.commit()
    finally:
        session.close()
    log.info("unique names set for %d people; %d alternative names stored", updated, stored)
    return 0


if __name__ == "__main__":
    sys.exit(main())
