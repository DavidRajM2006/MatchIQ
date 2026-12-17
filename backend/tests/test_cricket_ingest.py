import json
import zipfile
from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.cricket.ingest.__main__ import iter_match_files
from app.cricket.ingest.loader import LoadResult, Resolver, get_or_create_source, load_match
from app.cricket.ingest.schema import MatchFile
from app.cricket.models import CricketDelivery, CricketMatch, CricketWicket
from app.shared.models import DataKind, Person, Team
from tests.cricket_factory import synthetic_match

FIXTURES = Path(__file__).parent / "fixtures" / "cricsheet"


def _load(db: Session, raw: dict[str, Any], external_id: str = "synthetic-1") -> LoadResult:
    source = get_or_create_source(db)
    result = load_match(db, Resolver(db, source), external_id, MatchFile.model_validate(raw))
    db.commit()
    return result


def _count(db: Session, model: type) -> int:
    return db.scalar(select(func.count()).select_from(model)) or 0


def test_source_row_is_historical_with_attribution(db: Session) -> None:
    source = get_or_create_source(db)
    assert source.kind == DataKind.HISTORICAL
    assert "cricsheet.org" in source.attribution
    assert "ODC-BY" in source.licence


def test_load_synthetic_match(db: Session) -> None:
    assert _load(db, synthetic_match()) == LoadResult.INSERTED
    assert _count(db, CricketMatch) == 1
    assert _count(db, CricketDelivery) == 8 + 6 + 6 + 4
    assert _count(db, CricketWicket) == 3
    assert _count(db, Person) == 12
    assert _count(db, Team) == 2


def test_reimport_same_revision_is_noop(db: Session) -> None:
    _load(db, synthetic_match())
    assert _load(db, synthetic_match()) == LoadResult.UNCHANGED
    assert _count(db, CricketMatch) == 1
    assert _count(db, CricketDelivery) == 24


def test_newer_revision_replaces_match_without_orphans(db: Session) -> None:
    _load(db, synthetic_match())
    newer = synthetic_match(revision=2)
    newer["innings"][1]["overs"][0]["deliveries"].pop()  # correction: one ball fewer
    assert _load(db, newer) == LoadResult.UPDATED
    assert _count(db, CricketMatch) == 1
    assert _count(db, CricketDelivery) == 23  # old rows were cascaded away, not left behind
    assert _count(db, Person) == 12  # people are reused, not duplicated


def test_real_cricsheet_file_loads(db: Session) -> None:
    raw = json.loads((FIXTURES / "1525667.json").read_text(encoding="utf-8"))
    assert _load(db, raw, "1525667") == LoadResult.INSERTED
    m = db.scalars(select(CricketMatch)).one()
    assert m.external_id == "1525667"
    assert m.match_type == "T20"


@pytest.mark.parametrize(
    ("mutate", "message"),
    [
        (lambda m: m["innings"][0]["overs"][0]["deliveries"][0]["runs"].update(total=99), "total"),
        (
            lambda m: m["innings"][0]["overs"][0]["deliveries"][1]["extras"].update(wides=3),
            "extras",
        ),
        (
            lambda m: m["innings"][0]["overs"][0]["deliveries"][4]["wickets"][0].update(
                kind="vanished"
            ),
            "kind",
        ),
        (lambda m: m["info"]["registry"]["people"].pop("A3"), "registry"),
        (lambda m: m["info"]["outcome"].update(result="draw"), "exactly one"),
        (lambda m: m["info"]["toss"].update(winner="Gamma XI"), "Gamma XI"),
        (lambda m: m["meta"].update(data_version="2.0.0"), "data_version"),
        (lambda m: m["info"]["players"]["Beta XI"].__setitem__(5, "A1"), "both teams"),
        (
            lambda m: m["innings"][0]["overs"][0]["deliveries"][4]["wickets"][0].update(
                fielders=[{}]
            ),
            "no name",
        ),
    ],
    ids=[
        "runs",
        "extras",
        "wicket-kind",
        "registry",
        "outcome",
        "toss-team",
        "version",
        "same-name",
        "fielder",
    ],
)
def test_invalid_files_are_rejected(mutate: Any, message: str) -> None:
    raw = synthetic_match()
    mutate(raw)
    with pytest.raises(ValidationError, match=message):
        MatchFile.model_validate(raw)


def test_iter_match_files_reads_zip_and_ignores_other_members(tmp_path: Path) -> None:
    archive = tmp_path / "t.zip"
    with zipfile.ZipFile(archive, "w") as zf:
        zf.writestr("README.txt", "hello")
        zf.writestr("nested/../123.json", "{}")
        zf.writestr("456.json", "{}")
    ids = [ext_id for ext_id, _ in iter_match_files([archive])]
    assert sorted(ids) == ["123", "456"]
