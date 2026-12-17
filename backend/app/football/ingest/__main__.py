"""StatsBomb Open Data: list, download and import competitions.

    python -m app.football.ingest list
    python -m app.football.ingest download --season 43/106 --season 55/282
    python -m app.football.ingest import --season 43/106          # or no --season: all local

Seasons are given as COMPETITION_ID/SEASON_ID (see `list`). Files are saved under
data/raw/statsbomb/ mirroring the source's data/ folder; that folder is git-ignored
because the licence does not allow redistributing the data.
"""

import argparse
import json
import logging
import re
import sys
import urllib.request
from pathlib import Path
from typing import Any

from pydantic import TypeAdapter, ValidationError
from sqlalchemy.exc import IntegrityError

from app.core.db import get_sessionmaker
from app.football.ingest.loader import Resolver, get_or_create_source, load_match
from app.football.ingest.schema import CompetitionSeason, Event, Match, TeamLineup

log = logging.getLogger("app.football.ingest")

BASE_URL = "https://raw.githubusercontent.com/hudl/open-data/master/data/"
# competitions.json, matches/<id>/<id>.json, events/<id>.json, lineups/<id>.json
SAFE_PATH = re.compile(r"competitions\.json|matches/\d+/\d+\.json|(events|lineups)/\d+\.json")
DEFAULT_DIR = Path(__file__).resolve().parents[4] / "data" / "raw" / "statsbomb"

competitions_adapter = TypeAdapter(list[CompetitionSeason])
matches_adapter = TypeAdapter(list[Match])
lineups_adapter = TypeAdapter(list[TeamLineup])
events_adapter = TypeAdapter(list[Event])


def _season_arg(text: str) -> tuple[int, int]:
    try:
        c, s = text.split("/")
        return int(c), int(s)
    except ValueError:
        raise argparse.ArgumentTypeError("use COMPETITION_ID/SEASON_ID, e.g. 43/106") from None


def _fetch(relative: str, root: Path) -> Path:
    """Download one file unless it is already there (so interrupted downloads resume)."""
    target = root / relative
    if target.is_file():
        return target
    if not SAFE_PATH.fullmatch(relative):
        raise ValueError(f"refusing to download unexpected path {relative!r}")
    target.parent.mkdir(parents=True, exist_ok=True)
    # Always the fixed https:// base + a checked relative path, so no other scheme or host.
    req = urllib.request.Request(BASE_URL + relative, headers={"User-Agent": "MatchIQ-ingest"})  # noqa: S310
    with urllib.request.urlopen(req, timeout=60) as resp:  # noqa: S310
        body = resp.read()
    json.loads(body)  # refuse to save anything that isn't JSON
    tmp = target.with_suffix(".part")
    tmp.write_bytes(body)
    tmp.replace(target)
    return target


def _read(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _competitions(root: Path) -> list[CompetitionSeason]:
    return competitions_adapter.validate_python(_read(_fetch("competitions.json", root)))


def cmd_list(root: Path) -> int:
    for cs in sorted(_competitions(root), key=lambda c: (c.competition_name, c.season_name)):
        print(
            f"{cs.competition_id:>4}/{cs.season_id:<4} {cs.competition_name} {cs.season_name}"
            f" ({cs.competition_gender})"
        )
    return 0


def _pick(root: Path, wanted: list[tuple[int, int]]) -> list[CompetitionSeason]:
    available = {(c.competition_id, c.season_id): c for c in _competitions(root)}
    missing = [w for w in wanted if w not in available]
    if missing:
        raise SystemExit(f"not in competitions.json: {missing} (see `list`)")
    return [available[w] for w in wanted]


def cmd_download(root: Path, wanted: list[tuple[int, int]]) -> int:
    for cs in _pick(root, wanted):
        matches = matches_adapter.validate_python(
            _read(_fetch(f"matches/{cs.competition_id}/{cs.season_id}.json", root))
        )
        log.info("%s %s: %d matches", cs.competition_name, cs.season_name, len(matches))
        for n, m in enumerate(matches, start=1):
            _fetch(f"lineups/{m.match_id}.json", root)
            _fetch(f"events/{m.match_id}.json", root)
            if n % 20 == 0:
                log.info("  downloaded %d/%d", n, len(matches))
    return 0


def cmd_import(root: Path, wanted: list[tuple[int, int]], force: bool = False) -> int:
    if wanted:
        seasons = _pick(root, wanted)
    else:  # every season whose match list has been downloaded
        seasons = [
            c
            for c in _competitions(root)
            if (root / "matches" / str(c.competition_id) / f"{c.season_id}.json").is_file()
        ]
    counts = {"inserted": 0, "updated": 0, "unchanged": 0, "failed": 0}
    session = get_sessionmaker()()
    try:
        resolver = Resolver(session, get_or_create_source(session))
        session.commit()
        for cs in seasons:
            path = root / "matches" / str(cs.competition_id) / f"{cs.season_id}.json"
            matches = matches_adapter.validate_python(_read(path))
            log.info("%s %s: %d matches", cs.competition_name, cs.season_name, len(matches))
            for m in matches:
                try:
                    lineups = lineups_adapter.validate_python(
                        _read(root / "lineups" / f"{m.match_id}.json")
                    )
                    events = events_adapter.validate_python(
                        _read(root / "events" / f"{m.match_id}.json")
                    )
                    counts[load_match(session, resolver, cs, m, lineups, events, force=force)] += 1
                    session.commit()
                except (FileNotFoundError, ValidationError, ValueError, IntegrityError) as exc:
                    session.rollback()
                    resolver = Resolver(session, get_or_create_source(session))  # drop stale cache
                    counts["failed"] += 1
                    detail = str(exc).replace("\n", " | ")[:300]
                    log.error("match %s rejected: %s", m.match_id, detail)
    finally:
        session.close()
    log.info("done: %s", ", ".join(f"{k}={v}" for k, v in counts.items()))
    return 1 if counts["failed"] and not counts["inserted"] + counts["updated"] else 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m app.football.ingest", description=__doc__)
    parser.add_argument("command", choices=["list", "download", "import"])
    parser.add_argument(
        "--season", action="append", type=_season_arg, default=[], help="COMP/SEASON"
    )
    parser.add_argument("--dir", type=Path, default=DEFAULT_DIR, help="local copy of the data")
    parser.add_argument(
        "--force", action="store_true", help="re-import unchanged matches (after an app upgrade)"
    )
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    if args.command == "list":
        return cmd_list(args.dir)
    if args.command == "download":
        if not args.season:
            parser.error("download needs at least one --season (the full dataset is several GB)")
        return cmd_download(args.dir, args.season)
    return cmd_import(args.dir, args.season, args.force)


if __name__ == "__main__":
    sys.exit(main())
