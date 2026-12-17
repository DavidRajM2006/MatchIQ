"""Career statistics: pure aggregation rules, then the API against the synthetic match.

Expected numbers come from the hand-worked synthetic match in cricket_factory.py:
  Innings 1 (Alpha XI): A1 4 (3b, 1x4, run out) | A2 0 (1b, caught) | A3 7* (3b, 1x6)
                        A4 4 (6b, retired hurt) | A5 0* (6b)
  Bowling:  B3 2.0-1-13-1 (1 wide, 1 no-ball) | B4 1.0-0-4-0
  Innings 2 (Beta XI):  B1 22* (4b, 1x4, 3x6) | B2 0* (non-striker)  — A1 0.4-0-22-0
"""

import json
from datetime import date
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.cricket.ingest.loader import Resolver, get_or_create_source, load_match
from app.cricket.ingest.schema import MatchFile
from app.cricket.models import CricketBattingInnings, CricketBowlingInnings, CricketMatch
from app.cricket.stats import (
    BattingInnings,
    BowlingInnings,
    batting_from_deliveries,
    bowling_from_deliveries,
    summarize_batting,
    summarize_bowling,
)
from app.shared.models import Person, Team
from tests.cricket_factory import synthetic_match

FIXTURES = Path(__file__).parent / "fixtures" / "cricsheet"


def _bat(runs: int, balls: int = 10, dismissed: bool = True) -> BattingInnings:
    return BattingInnings(1, date(2026, 1, 1), "T20", 1, runs, balls, 0, 0, dismissed)


def _bowl(wkts: int, runs: int, balls: int = 24, bpo: int = 6) -> BowlingInnings:
    return BowlingInnings(1, date(2026, 1, 1), "T20", 1, bpo, balls, runs, wkts)


# ------------------------------------------------------------------ pure aggregation rules


def test_batting_summary_rules() -> None:
    s = summarize_batting(
        [_bat(100), _bat(55), _bat(0), _bat(0, dismissed=False), _bat(100, dismissed=False)]
    )
    assert (s.innings, s.not_outs, s.runs) == (5, 2, 255)
    assert s.average == 85.0  # 255 / 3 dismissals
    assert (s.hundreds, s.fifties, s.ducks) == (2, 1, 1)  # 0* is not a duck
    assert s.highest_score == "100*"  # not-out wins a tie for highest score


def test_batting_average_undefined_without_dismissals() -> None:
    s = summarize_batting([_bat(30, dismissed=False)])
    assert s.average is None
    assert s.strike_rate == 300.0


def test_bowling_summary_rules() -> None:
    s = summarize_bowling([_bowl(3, 40), _bowl(3, 20), _bowl(5, 50), _bowl(4, 10)])
    assert s.best == "5/50"  # most wickets first
    assert (s.four_wickets, s.five_wickets) == (1, 1)
    assert s.average == round(120 / 15, 2)
    assert s.overs == "16.0"
    assert s.economy == round(120 / 16, 2)
    tie = summarize_bowling([_bowl(3, 40), _bowl(3, 20)])
    assert tie.best == "3/20"  # same wickets: fewer runs is better


def test_eight_ball_overs_use_match_over_length() -> None:
    s = summarize_bowling([_bowl(1, 16, balls=16, bpo=8), _bowl(1, 12, balls=12, bpo=6)])
    assert s.overs is None  # mixed over lengths can't be shown as "O.B"
    assert s.economy == round(28 / (2 + 2), 2)


# ------------------------------------------------------------------ API


def _load(db: Session, raw: dict[str, Any], external_id: str) -> None:
    source = get_or_create_source(db)
    load_match(db, Resolver(db, source), external_id, MatchFile.model_validate(raw))
    db.commit()


def _pid(db: Session, name: str) -> int:
    return int(db.scalars(select(Person.id).where(Person.name == name)).one())


def _team(db: Session, name: str) -> int:
    return int(db.scalars(select(Team.id).where(Team.name == name)).one())


def test_player_profile_single_match(client: TestClient, db: Session) -> None:
    _load(db, synthetic_match(), "syn-1")
    body = client.get(f"/api/v1/cricket/players/{_pid(db, 'B3')}").json()
    assert body["name"] == "B3"
    assert body["matches"] == 1
    assert body["teams"][0]["team"]["name"] == "Beta XI"
    assert body["source"]["kind"] == "historical"
    (bowl,) = body["bowling"]
    assert bowl == {
        "match_type": "T20",
        "matches": 1,
        "innings": 1,
        "balls": 12,
        "overs": "2.0",
        "maidens": 1,
        "runs": 13,
        "wickets": 1,
        "best": "1/13",
        "average": 13.0,
        "economy": 6.5,
        "strike_rate": 12.0,
        "four_wickets": 0,
        "five_wickets": 0,
    }
    assert body["batting"] == []  # B3 did not bat


def test_career_adds_up_across_matches(client: TestClient, db: Session) -> None:
    _load(db, synthetic_match(), "syn-1")
    _load(db, synthetic_match(), "syn-2")

    a3 = client.get(f"/api/v1/cricket/players/{_pid(db, 'A3')}").json()["batting"][0]
    assert (a3["matches"], a3["innings"], a3["not_outs"], a3["runs"]) == (2, 2, 2, 14)
    assert a3["average"] is None
    assert a3["highest_score"] == "7*"
    assert a3["sixes"] == 2

    a2 = client.get(f"/api/v1/cricket/players/{_pid(db, 'A2')}").json()["batting"][0]
    assert (a2["runs"], a2["ducks"], a2["average"]) == (0, 2, 0.0)

    a4 = client.get(f"/api/v1/cricket/players/{_pid(db, 'A4')}").json()["batting"][0]
    assert a4["not_outs"] == 2  # retired hurt is not a dismissal
    assert a4["fours"] == 0  # the all-run four is not a boundary

    b2 = client.get(f"/api/v1/cricket/players/{_pid(db, 'B2')}").json()["batting"][0]
    assert (b2["innings"], b2["balls"]) == (2, 0)  # batted (non-striker) without facing


def test_player_filters_and_errors(client: TestClient, db: Session) -> None:
    _load(db, synthetic_match(), "syn-1")
    a1 = _pid(db, "A1")
    beta = _team(db, "Beta XI")
    filtered = client.get(f"/api/v1/cricket/players/{a1}", params={"team_id": beta}).json()
    assert filtered["batting"] == [] and filtered["bowling"] == []
    assert (
        client.get(f"/api/v1/cricket/players/{a1}", params={"match_type": "Test"}).json()["batting"]
        == []
    )
    assert client.get("/api/v1/cricket/players/999999").status_code == 404


def test_player_innings_newest_first(client: TestClient, db: Session) -> None:
    older = synthetic_match()
    newer = synthetic_match()
    newer["info"]["dates"] = ["2026-02-01"]
    _load(db, older, "syn-1")
    _load(db, newer, "syn-2")
    body = client.get(f"/api/v1/cricket/players/{_pid(db, 'A1')}/innings").json()
    assert [i["date"] for i in body["batting"]] == ["2026-02-01", "2026-01-02"]
    assert body["batting"][0]["opponent"]["name"] == "Beta XI"
    assert body["batting"][0]["not_out"] is False
    assert body["bowling"][0] | {"match_id": 0} == {
        "match_id": 0,
        "date": "2026-02-01",
        "match_type": "T20",
        "opponent": {"id": _team(db, "Beta XI"), "name": "Beta XI"},
        "overs": "0.4",
        "maidens": 0,
        "runs": 22,
        "wickets": 0,
    }


def test_player_search(client: TestClient, db: Session) -> None:
    _load(db, synthetic_match(), "syn-1")
    found = client.get("/api/v1/cricket/players", params={"q": "a1"}).json()
    assert [p["name"] for p in found] == ["A1"]
    assert found[0]["matches"] == 1
    assert client.get("/api/v1/cricket/players", params={"q": "%_"}).json() == []
    assert client.get("/api/v1/cricket/players", params={"q": "a"}).status_code == 422


def test_batting_leaders(client: TestClient, db: Session) -> None:
    _load(db, synthetic_match(), "syn-1")
    top = client.get("/api/v1/cricket/leaders/batting").json()
    assert [(r["rank"], r["player"]["name"], r["runs"]) for r in top[:2]] == [
        (1, "B1", 22),
        (2, "A3", 7),
    ]
    assert top[0]["sixes"] == 3 and top[0]["not_outs"] == 1 and top[0]["average"] is None

    by_avg = client.get("/api/v1/cricket/leaders/batting", params={"sort": "average"}).json()
    assert by_avg[0]["player"]["name"] == "A1"  # 4 runs / 1 dismissal; not-outs have no average
    assert (
        client.get("/api/v1/cricket/leaders/batting", params={"sort": "bogus"}).status_code == 422
    )


def test_bowling_leaders(client: TestClient, db: Session) -> None:
    _load(db, synthetic_match(), "syn-1")
    top = client.get("/api/v1/cricket/leaders/bowling").json()
    assert (top[0]["player"]["name"], top[0]["wickets"], top[0]["overs"]) == ("B3", 1, "2.0")
    econ = client.get("/api/v1/cricket/leaders/bowling", params={"sort": "economy"}).json()
    assert [(r["player"]["name"], r["economy"]) for r in econ] == [
        ("B4", 4.0),
        ("B3", 6.5),
        ("A1", 33.0),
    ]
    qualified = client.get("/api/v1/cricket/leaders/bowling", params={"min_innings": 2}).json()
    assert qualified == []


def test_head_to_head(client: TestClient, db: Session) -> None:
    _load(db, synthetic_match(), "syn-1")
    alpha, beta = _team(db, "Alpha XI"), _team(db, "Beta XI")
    body = client.get(
        f"/api/v1/cricket/teams/{alpha}/head-to-head", params={"opponent_id": beta}
    ).json()
    assert {k: body[k] for k in ("played", "won", "lost", "tied", "drawn", "no_result")} == {
        "played": 1,
        "won": 0,
        "lost": 1,
        "tied": 0,
        "drawn": 0,
        "no_result": 0,
    }
    matches = client.get(
        "/api/v1/cricket/matches", params={"team_id": alpha, "opponent_id": beta}
    ).json()
    assert matches["total"] == 1
    same = client.get(f"/api/v1/cricket/teams/{alpha}/head-to-head", params={"opponent_id": alpha})
    assert same.status_code == 400
    missing = client.get(f"/api/v1/cricket/teams/{alpha}/head-to-head", params={"opponent_id": 999})
    assert missing.status_code == 404


def test_match_progression(client: TestClient, db: Session) -> None:
    _load(db, synthetic_match(), "syn-1")
    match_id = client.get("/api/v1/cricket/matches").json()["items"][0]["id"]
    body = client.get(f"/api/v1/cricket/matches/{match_id}/progression").json()
    first, second = body["innings"]
    assert [(o["over"], o["runs"], o["wickets"]) for o in first["overs"]] == [
        (1, 14, 2),
        (2, 6, 0),  # retired hurt is not a team wicket
        (3, 0, 0),
    ]
    assert first["overs"][-1]["cumulative_runs"] == 20
    assert second["overs"][-1]["cumulative_runs"] == 22


def test_scorecard_links_players(client: TestClient, db: Session) -> None:
    _load(db, synthetic_match(), "syn-1")
    match_id = client.get("/api/v1/cricket/matches").json()["items"][0]["id"]
    card = client.get(f"/api/v1/cricket/matches/{match_id}/scorecard").json()
    a1 = card["innings"][0]["batting"][0]
    assert a1["name"] == "A1" and a1["player_id"] == _pid(db, "A1")
    assert card["innings"][0]["bowling"][0]["player_id"] == _pid(db, "B3")


def test_real_match_career_matches_scorecard(client: TestClient, db: Session) -> None:
    """For a single real match, each player's career line must equal their scorecard line."""
    raw = json.loads((FIXTURES / "1525667.json").read_text(encoding="utf-8"))
    _load(db, raw, "1525667")
    match_id = client.get("/api/v1/cricket/matches").json()["items"][0]["id"]
    card = client.get(f"/api/v1/cricket/matches/{match_id}/scorecard").json()
    for inn in card["innings"]:
        for b in inn["batting"]:
            career = client.get(f"/api/v1/cricket/players/{b['player_id']}").json()["batting"][0]
            assert (career["runs"], career["balls"], career["fours"], career["sixes"]) == (
                b["runs"],
                b["balls"],
                b["fours"],
                b["sixes"],
            )
            assert career["not_outs"] == (1 if b["dismissal"] in ("not out", "retired hurt") else 0)
        for bw in inn["bowling"]:
            career = client.get(f"/api/v1/cricket/players/{bw['player_id']}").json()["bowling"][0]
            assert (career["overs"], career["runs"], career["wickets"], career["maidens"]) == (
                bw["overs"],
                bw["runs"],
                bw["wickets"],
                bw["maidens"],
            )


def test_summary_tables_match_deliveries(db: Session) -> None:
    """The stored per-innings rows must equal a fresh computation from deliveries."""
    raw = json.loads((FIXTURES / "1525667.json").read_text(encoding="utf-8"))
    _load(db, raw, "1525667")
    match_id = db.scalars(select(CricketMatch.id)).one()

    fresh_bat = {
        (r.innings_id, r.person_id): (r.runs, r.balls, r.fours, r.sixes, bool(r.dismissed))
        for r in db.execute(batting_from_deliveries(match_id))
    }
    stored_bat = {
        (r.innings_id, r.person_id): (r.runs, r.balls, r.fours, r.sixes, r.dismissed)
        for r in db.scalars(select(CricketBattingInnings))
    }
    assert stored_bat == fresh_bat and len(stored_bat) > 10

    fresh_bowl = {
        (r.innings_id, r.person_id): (r.balls, r.runs, r.wickets)
        for r in db.execute(bowling_from_deliveries(match_id))
    }
    stored_bowl = {
        (r.innings_id, r.person_id): (r.balls, r.runs, r.wickets)
        for r in db.scalars(select(CricketBowlingInnings))
    }
    assert stored_bowl == fresh_bowl and len(stored_bowl) > 5


def test_reimport_replaces_summary_rows(db: Session) -> None:
    _load(db, synthetic_match(), "syn-1")
    before = db.scalar(select(func.count()).select_from(CricketBattingInnings))
    _load(db, synthetic_match(revision=2), "syn-1")
    after = db.scalar(select(func.count()).select_from(CricketBattingInnings))
    assert before == after == 7  # 5 Alpha batters + B1 + B2, no stale duplicates
