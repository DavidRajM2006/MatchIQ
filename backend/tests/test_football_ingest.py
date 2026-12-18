"""Football ingestion with an INVENTED StatsBomb-format match (tests/football_factory.py)."""

import json
from pathlib import Path
from typing import Any

import pytest
from pydantic import TypeAdapter, ValidationError
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.football.ingest import __main__ as cli
from app.football.ingest.loader import (
    Resolver,
    card_clock,
    get_or_create_source,
    load_match,
    minutes_played,
)
from app.football.ingest.schema import Card, CompetitionSeason, Event, Match, TeamLineup
from app.football.models import (
    FootballEvent,
    FootballLineupPlayer,
    FootballMatch,
    FootballPass,
    FootballShot,
)
from app.shared.models import Person
from tests import football_factory as ff


def _load(
    db: Session, match: dict[str, Any] | None = None, events: list[dict[str, Any]] | None = None
) -> str:
    result = load_match(
        db,
        Resolver(db, get_or_create_source(db)),
        CompetitionSeason.model_validate(ff.competition_season()),
        Match.model_validate(match or ff.match()),
        TypeAdapter(list[TeamLineup]).validate_python(ff.lineups()),
        TypeAdapter(list[Event]).validate_python(events if events is not None else ff.events()),
    )
    db.commit()
    return result


def _count(db: Session, model: Any) -> int:
    return int(db.scalar(select(func.count()).select_from(model)) or 0)


def test_import_matches_hand_calculation(db: Session) -> None:
    assert _load(db) == "inserted"
    m = db.scalars(select(FootballMatch)).one()
    assert (m.home_score, m.away_score, m.home_penalties, m.away_penalties) == (2, 1, None, None)
    assert (m.stage, m.referee, m.season.competition.name, m.season.name) == (
        "Final",
        "A Referee",
        "Invented Cup",
        "2030",
    )
    assert _count(db, FootballEvent) == len(ff.events())
    shots = db.scalars(select(FootballShot).order_by(FootballShot.idx)).all()
    assert [(s.outcome, s.xg) for s in shots] == [
        ("Goal", 0.35),
        ("Saved", 0.12),
        ("Goal", 0.5),
        ("Off T", 0.05),
    ]
    passes = db.scalars(select(FootballPass).order_by(FootballPass.idx)).all()
    assert [p.completed for p in passes] == [True, False, True, True]
    assert [p.is_shot_assist for p in passes] == [False, False, True, False]
    assert passes[3].is_goal_assist and passes[3].is_cross


def test_event_outcomes_and_end_locations_come_from_type_details(db: Session) -> None:
    _load(db)
    by_type = {e.type: e for e in db.scalars(select(FootballEvent))}
    assert (by_type["Carry"].end_x, by_type["Carry"].end_y) == (60.0, 42.0)
    assert by_type["Duel"].outcome == "Won"
    assert by_type["Substitution"].outcome == "Tactical"


def test_lineup_minutes_and_starters(db: Session) -> None:
    _load(db)
    rows = {
        name: lp
        for lp, name in db.execute(
            select(FootballLineupPlayer, Person.name).join(
                Person, Person.id == FootballLineupPlayer.person_id
            )
        )
    }
    assert (rows["H1"].started, rows["H1"].minutes) == (True, 90)
    assert (rows["H11"].started, rows["H11"].minutes) == (True, 60)
    assert (rows["H12"].started, rows["H12"].minutes, rows["H12"].position) == (
        False,
        30,
        "Left Wing",
    )
    assert (rows["A12"].started, rows["A12"].minutes) == (False, None)  # unused substitute


def test_minutes_played_rules() -> None:
    # A full match is 90 minutes whatever the stoppage time; 120 with extra time.
    assert minutes_played([("00:00", 1, None, None)], last_period=2) == 90
    assert minutes_played([("00:00", 1, None, None)], last_period=4) == 120
    # Position change at 30:00, then off at 80:00: 80 minutes.
    assert minutes_played([("00:00", 1, "30:00", 1), ("30:00", 1, "80:00", 2)], 2) == 80
    # Off in first-half stoppage (51:00, period 1) counts as 45; the second half restarts at
    # 45:00, so a sub coming on then plays 45, not 39.
    assert minutes_played([("00:00", 1, "51:00", 1)], 2) == 45
    assert minutes_played([("45:00", 2, None, None)], 2) == 45
    # On in second-half stoppage: still an appearance, credited 1 minute.
    assert minutes_played([("93:00", 2, None, None)], 2) == 1
    # On at 100:00 in extra time, to the end: 20.
    assert minutes_played([("100:00", 3, None, None)], 4) == 20
    # No period given: worked out from the clock.
    assert minutes_played([("60:00", None, None, None)], 2) == 30
    # Real case (Messi, 2022 final): a shoot-out "off" and "on" stamped with first-half
    # times must not add a second spell on top of the first: still 120.
    messi = [("00:00", 1, "115:32", 4), ("115:32", 4, "28:11", 1), ("28:19", 1, None, None)]
    assert minutes_played(messi, last_period=4) == 120
    assert minutes_played([], 2) is None


def test_shootout_goals_are_not_part_of_the_score(db: Session) -> None:
    _load(db, events=ff.events(shootout=True))
    m = db.scalars(select(FootballMatch)).one()
    assert (m.home_score, m.away_score, m.home_penalties, m.away_penalties) == (2, 1, 1, 0)


def test_score_mismatch_is_rejected_and_nothing_written(db: Session) -> None:
    with pytest.raises(ValueError, match="events add up to 2-1 but the official score is 3-1"):
        _load(db, match=ff.match(home_score=3))
    db.rollback()
    assert _count(db, FootballMatch) == 0 and _count(db, FootballEvent) == 0


def test_reimport_is_idempotent_and_updates_replace(db: Session) -> None:
    _load(db)
    assert _load(db) == "unchanged"
    assert _load(db, match=ff.match(last_updated="2030-06-03T00:00:00.000")) == "updated"
    assert _count(db, FootballMatch) == 1
    assert _count(db, FootballEvent) == len(ff.events())  # replaced, not duplicated
    assert _count(db, FootballShot) == 4


@pytest.mark.parametrize(
    ("mutate", "message"),
    [
        (lambda ev: ev[5].update(period=7), "unknown period"),
        (lambda ev: ev[5].pop("shot"), "no shot details"),
        (lambda ev: ev[5]["shot"].update(statsbomb_xg=1.5), "less than or equal to 1"),
        (lambda ev: ev[5].update(location=[1.0]), "x and y"),
    ],
    ids=["period", "shot-details", "xg", "location"],
)
def test_invalid_events_are_rejected(mutate: Any, message: str) -> None:
    events = ff.events()
    mutate(events)
    with pytest.raises(ValidationError, match=message):
        TypeAdapter(list[Event]).validate_python(events)


def test_same_team_twice_is_rejected() -> None:
    bad = ff.match(
        away_team={"away_team_id": 1, "away_team_name": "Home FC", "away_team_gender": "male"}
    )
    with pytest.raises(ValidationError, match="same"):
        Match.model_validate(bad)


def _write_local_copy(root: Path, match_data: dict[str, Any] | None = None) -> None:
    files = {
        "competitions.json": [ff.competition_season()],
        "matches/900/901.json": [match_data or ff.match()],
        "lineups/5001.json": ff.lineups(),
        "events/5001.json": ff.events(),
    }
    for rel, data in files.items():
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        (root / rel).write_text(json.dumps(data), encoding="utf-8")


def test_cli_imports_a_local_copy_without_network(
    tmp_path: Path, db: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    _write_local_copy(tmp_path)
    monkeypatch.setattr(cli, "get_sessionmaker", lambda: lambda: db)
    monkeypatch.setattr(db, "close", lambda: None)
    assert cli.main(["import", "--dir", str(tmp_path)]) == 0
    assert _count(db, FootballMatch) == 1
    assert cli.main(["import", "--dir", str(tmp_path), "--season", "900/901"]) == 0  # unchanged


def test_cli_reports_rejected_matches(
    tmp_path: Path, db: Session, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    _write_local_copy(tmp_path, ff.match(home_score=5))
    monkeypatch.setattr(cli, "get_sessionmaker", lambda: lambda: db)
    monkeypatch.setattr(db, "close", lambda: None)
    assert cli.main(["import", "--dir", str(tmp_path)]) == 1
    assert "match 5001 rejected: events add up to 2-1" in caplog.text


def test_downloads_only_expected_paths(tmp_path: Path) -> None:
    for bad in [
        "../secrets.json",
        "events/1.json?x=1",
        "https://evil.example/x.json",
        "events/abc.json",
    ]:
        with pytest.raises(ValueError, match="unexpected path"):
            cli._fetch(bad, tmp_path)


def test_unknown_season_is_reported(tmp_path: Path) -> None:
    _write_local_copy(tmp_path)
    with pytest.raises(SystemExit, match="not in competitions.json"):
        cli.main(["download", "--dir", str(tmp_path), "--season", "1/2"])


def test_card_times_cut_short_by_the_source_are_repaired_from_the_foul() -> None:
    foul: dict[str, Any] = next(e for e in ff.events() if e.get("player")) | {
        "type": {"id": 22, "name": "Foul Committed"},
        "period": 4,
        "minute": 113,
        "second": 27,
    }
    events = [Event.model_validate(foul)]
    player = foul["player"]["id"]

    def card(time: str, period: int) -> Card:
        return Card(card_type="Yellow Card", period=period, time=time)

    assert card_clock(card("11:27", 4), player, events) == "113:27"
    assert card_clock(card("11:28", 4), player, events) == "11:28"  # no such foul: unchanged
    assert card_clock(card("11:27", 4), player + 1, events) == "11:27"
    assert card_clock(card("11:27", 1), player, events) == "11:27"  # a real 11th-minute card
