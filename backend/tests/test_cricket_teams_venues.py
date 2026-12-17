"""Partnerships, fall of wickets, team pages and venue pages.

Expected numbers are worked out by hand from the synthetic match (cricket_factory.py):
  Innings 1 (Alpha XI, 20 all told):
    1st wkt  A1-A2   6 runs (A1 4, A2 0, + wide + leg-bye), 4 balls  -> FoW 1-6  (A2, 0.4)
    2nd wkt  A1-A3   8 runs (A1 0, A3 7, + no-ball),        3 balls  -> FoW 2-14 (A1, 1.0)
    3rd wkt  A3-A4   6 runs (A3 0, A4 4, + 2 byes),         6 balls, ended: A4 retired hurt
    3rd wkt  A3-A5   0 runs,                                6 balls, unbroken
  Innings 2 (Beta XI, 22/0): B1-B2 22 runs (B1 22), 4 balls, unbroken
"""

import json
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.cricket.ingest.loader import Resolver, get_or_create_source, load_match
from app.cricket.ingest.schema import MatchFile
from app.cricket.models import CricketMatch
from app.shared.models import Team, Venue
from tests.cricket_factory import synthetic_match

FIXTURES = Path(__file__).parent / "fixtures" / "cricsheet"
API = "/api/v1/cricket"


def _load(db: Session, raw: dict[str, Any], external_id: str) -> int:
    source = get_or_create_source(db)
    load_match(db, Resolver(db, source), external_id, MatchFile.model_validate(raw))
    db.commit()
    return int(
        db.scalars(select(CricketMatch.id).where(CricketMatch.external_id == external_id)).one()
    )


def _team(db: Session, name: str) -> int:
    return int(db.scalars(select(Team.id).where(Team.name == name)).one())


def _scorecard(client: TestClient, match_id: int) -> list[dict[str, Any]]:
    resp = client.get(f"{API}/matches/{match_id}/scorecard")
    assert resp.status_code == 200
    return list(resp.json()["innings"])


# --------------------------------------------------------------------------- partnerships


def test_partnerships_match_hand_calculation(client: TestClient, db: Session) -> None:
    first, second = _scorecard(client, _load(db, synthetic_match(), "syn-1"))
    got = [
        (
            p["wicket"],
            p["batter1"],
            p["batter1_runs"],
            p["batter2"],
            p["batter2_runs"],
            p["runs"],
            p["balls"],
            p["unbroken"],
        )
        for p in first["partnerships"]
    ]
    assert got == [
        (1, "A1", 4, "A2", 0, 6, 4, False),
        (2, "A1", 0, "A3", 7, 8, 3, False),
        (3, "A3", 0, "A4", 4, 6, 6, False),
        (3, "A3", 0, "A5", 0, 0, 6, True),
    ]
    assert all(p["batter1_id"] and p["batter2_id"] for p in first["partnerships"])
    assert [
        (w["wicket"], w["score"], w["player_out"], w["overs"]) for w in first["fall_of_wickets"]
    ] == [
        (1, 6, "A2", "0.4"),
        (2, 14, "A1", "1.0"),
    ]
    [stand] = second["partnerships"]
    assert (stand["batter1"], stand["batter1_runs"], stand["runs"], stand["unbroken"]) == (
        "B1",
        22,
        22,
        True,
    )
    assert second["fall_of_wickets"] == []


def test_fall_of_wickets_includes_pre_innings_penalty(client: TestClient, db: Session) -> None:
    raw = synthetic_match()
    raw["innings"][0]["penalty_runs"] = {"pre": 5}
    first = _scorecard(client, _load(db, raw, "syn-pen"))[0]
    assert [w["score"] for w in first["fall_of_wickets"]] == [11, 19]


def test_real_match_partnerships_add_up(client: TestClient, db: Session) -> None:
    raw = json.loads((FIXTURES / "1525667.json").read_text(encoding="utf-8"))
    for inn in _scorecard(client, _load(db, raw, "1525667")):
        penalty = inn["penalty_runs_pre"] + inn["penalty_runs_post"]
        assert sum(p["runs"] for p in inn["partnerships"]) + penalty == inn["total"]
        assert len(inn["fall_of_wickets"]) == inn["wickets"]
        scores = [w["score"] for w in inn["fall_of_wickets"]]
        assert scores == sorted(scores)
        for p in inn["partnerships"]:
            assert p["batter1_runs"] + p["batter2_runs"] <= p["runs"]


# --------------------------------------------------------------------------- teams


def test_team_profile(client: TestClient, db: Session) -> None:
    _load(db, synthetic_match(), "syn-1")
    alpha, beta = _team(db, "Alpha XI"), _team(db, "Beta XI")

    body = client.get(f"{API}/teams/{alpha}").json()
    assert body["team"] == {"id": alpha, "name": "Alpha XI", "gender": "male"}
    [rec] = body["records"]
    assert (rec["match_type"], rec["played"], rec["won"], rec["lost"], rec["win_pct"]) == (
        "T20",
        1,
        0,
        1,
        0.0,
    )
    assert body["opponents"] == [
        {"opponent": {"id": beta, "name": "Beta XI"}, "played": 1, "won": 0, "lost": 1}
    ]
    assert [(b["player"]["name"], b["runs"]) for b in body["top_batters"]][0] == ("A3", 7)
    # Alpha's bowler was A1 (0.4 overs, no wickets); Beta's batters are not Alpha's players.
    assert [b["player"]["name"] for b in body["top_bowlers"]] == ["A1"]
    assert body["source"]["slug"] == "cricsheet"

    beta_rec = client.get(f"{API}/teams/{beta}").json()["records"][0]
    assert (beta_rec["won"], beta_rec["win_pct"]) == (1, 100.0)


def test_team_profile_format_filter_and_errors(client: TestClient, db: Session) -> None:
    _load(db, synthetic_match(), "syn-1")
    alpha = _team(db, "Alpha XI")
    empty = client.get(f"{API}/teams/{alpha}", params={"match_type": "Test"}).json()
    assert empty["records"] == [] and empty["top_batters"] == []
    assert client.get(f"{API}/teams/999999").status_code == 404
    assert client.get(f"{API}/teams/0").status_code == 422


# --------------------------------------------------------------------------- venues


def test_venue_list_and_search(client: TestClient, db: Session) -> None:
    _load(db, synthetic_match(), "syn-1")
    second = synthetic_match()
    second["info"]["event"]["match_number"] = 2
    _load(db, second, "syn-2")
    venues = client.get(f"{API}/venues").json()
    assert [(v["name"], v["city"], v["matches"]) for v in venues] == [
        ("Synthetic Oval", "Testville", 2)
    ]
    assert client.get(f"{API}/venues", params={"q": "testv"}).json()[0]["matches"] == 2
    assert client.get(f"{API}/venues", params={"q": "100%"}).json() == []


def test_venue_profile(client: TestClient, db: Session) -> None:
    match_id = _load(db, synthetic_match(), "syn-1")
    venue_id = int(db.scalars(select(Venue.id)).one())
    body = client.get(f"{API}/venues/{venue_id}").json()
    assert body["venue"]["name"] == "Synthetic Oval"
    [rec] = body["records"]
    assert {k: rec[k] for k in ("match_type", "matches", "results")} == {
        "match_type": "T20",
        "matches": 1,
        "results": 1,
    }
    assert (rec["won_batting_first"], rec["won_batting_second"]) == (0, 1)
    assert rec["avg_first_innings"] == 20.0
    high = rec["highest_total"]
    assert (high["match_id"], high["team"]["name"], high["total"], high["wickets"]) == (
        match_id,
        "Beta XI",
        22,
        0,
    )
    assert rec["lowest_all_out"] is None  # nobody lost 10 wickets
    assert body["top_batters"][0]["player"]["name"] == "B1"
    assert client.get(f"{API}/venues/999999").status_code == 404


def test_leaders_venue_filter(client: TestClient, db: Session) -> None:
    _load(db, synthetic_match(), "syn-1")
    venue_id = int(db.scalars(select(Venue.id)).one())
    here = client.get(f"{API}/leaders/batting", params={"venue_id": venue_id}).json()
    elsewhere = client.get(f"{API}/leaders/batting", params={"venue_id": venue_id + 1}).json()
    assert here[0]["player"]["name"] == "B1" and elsewhere == []
