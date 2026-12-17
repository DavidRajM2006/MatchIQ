"""Import Cricsheet JSON files.

Usage (from backend/):
    python -m app.cricket.ingest path/to/t20s_json.zip
    python -m app.cricket.ingest path/to/folder path/to/1234.json --limit 50

Accepts .zip archives (as downloaded from https://cricsheet.org/downloads/), folders of
.json files, or single .json files. Each match is committed separately; failures are
reported and skipped, and the exit code is 1 if any file failed.
"""

import argparse
import json
import logging
import sys
import zipfile
from collections import Counter
from collections.abc import Iterator
from pathlib import Path

from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.core.db import get_sessionmaker
from app.cricket.ingest.loader import LoadResult, Resolver, get_or_create_source, load_match
from app.cricket.ingest.schema import MatchFile
from app.cricket.models import CricketMatch
from app.cricket.stats import refresh_match_stats

log = logging.getLogger("matchiq.ingest.cricsheet")

MAX_FILE_BYTES = 20 * 1024 * 1024  # a large Test match is ~1 MB; anything huge is suspicious


def iter_match_files(paths: list[Path]) -> Iterator[tuple[str, bytes]]:
    """Yield (external_id, raw bytes) for every match JSON found."""
    for path in paths:
        if path.suffix == ".zip":
            with zipfile.ZipFile(path) as zf:
                for member in sorted(zf.namelist()):
                    name = Path(member).name  # ignore any directory parts in the archive
                    if not name.endswith(".json"):
                        continue
                    if zf.getinfo(member).file_size > MAX_FILE_BYTES:
                        log.warning("skipping oversized %s", member)
                        continue
                    yield name.removesuffix(".json"), zf.read(member)
        elif path.is_dir():
            for f in sorted(path.glob("*.json")):
                yield f.stem, f.read_bytes()
        elif path.suffix == ".json":
            yield path.stem, path.read_bytes()
        else:
            raise SystemExit(f"Not a .zip, .json or folder: {path}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("paths", nargs="*", type=Path)
    parser.add_argument(
        "--rebuild-stats",
        action="store_true",
        help="recompute the per-innings summary tables for every imported match",
    )
    parser.add_argument("--limit", type=int, default=None, help="stop after N matches")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    if args.rebuild_stats:
        return rebuild_stats()
    if not args.paths:
        parser.error("give at least one .zip, .json or folder (or --rebuild-stats)")

    session = get_sessionmaker()()
    counts: Counter[str] = Counter()
    try:
        source = get_or_create_source(session)
        session.commit()
        resolver = Resolver(session, source)
        for n, (external_id, raw) in enumerate(iter_match_files(args.paths)):
            if args.limit is not None and n >= args.limit:
                break
            try:
                data = MatchFile.model_validate(json.loads(raw))
                result = load_match(session, resolver, external_id, data)
                session.commit()
                counts[result] += 1
            except (ValidationError, ValueError, IntegrityError) as exc:
                session.rollback()
                resolver = Resolver(session, source)  # cached ids may have been rolled back
                counts["failed"] += 1
                log.error(
                    "match %s rejected: %s", external_id, " | ".join(str(exc).splitlines()[:3])
                )
    finally:
        session.close()

    log.info(
        "done: %s",
        ", ".join(f"{k}={counts[k]}" for k in [*LoadResult, "failed"]),
    )
    return 1 if counts["failed"] else 0


def rebuild_stats() -> int:
    session = get_sessionmaker()()
    try:
        ids = list(session.scalars(select(CricketMatch.id).order_by(CricketMatch.id)))
        for n, match_id in enumerate(ids, start=1):
            refresh_match_stats(session, match_id)
            if n % 200 == 0:
                session.commit()
                log.info("rebuilt %d/%d matches", n, len(ids))
        session.commit()
        log.info("rebuilt summary statistics for %d matches", len(ids))
    finally:
        session.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
