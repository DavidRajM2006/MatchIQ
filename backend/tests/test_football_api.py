"""Football API against the INVENTED match in tests/football_factory.py (worked out by hand)."""

from typing import Any

from fastapi.testclient import TestClient
from pydantic import TypeAdapter
from sqlalchemy.orm import Session

from app.football.ingest.loader import Resolver, get_or_create_source, load_match
from app.football.ingest.schema import CompetitionSeason, Event, Match, TeamLineup
from tests import football_factory as ff

API = "/api/v1/football"


def _load(db: Session, *, shootout: bool = False, **match: Any) -> None:
    load_match(
        db,
        Resolver(db, get_or_create_source(db)),
        CompetitionSeason.model_validate(ff.competition_season()),
        Match.model_validate(ff.match(**match)),
        TypeAdapter(list[TeamLineup]).validate_python(ff.lineups()),
        TypeAdapter(list[Event]).validate_python(ff.events(shootout=shootout)),
    )
    db.commit()


def _match_id(client: TestClient) -> int:
    return int(client.get(f"{API}/matches").json()["items"][0]["id"])


def test_competitions_and_match_list(client: TestClient, db: Session) -> None:
    _load(db)
    [comp] = client.get(f"{API}/competitions").json()
    assert (comp["name"], comp["gender"], comp["is_international"]) == (
        "Invented Cup",
        "male",
        True,
    )
    assert [(s["name"], s["matches"]) for s in comp["seasons"]] == [("2030", 1)]

    page = client.get(f"{API}/matches").json()
    assert page["total"] == 1
    m = page["items"][0]
    assert m["summary"] == "Home FC 2-1 Away FC"
    assert (m["stage"], m["venue"]["name"], m["competition"]["name"]) == (
        "Final",
        "Invented Arena",
        "Invented Cup",
    )

    home_id = m["home_team"]["id"]
    assert client.get(f"{API}/matches", params={"team_id": home_id}).json()["total"] == 1
    assert (
        client.get(f"{API}/matches", params={"season_id": m["season"]["id"] + 1}).json()["total"]
        == 0
    )
    assert client.get(f"{API}/matches", params={"gender": "female"}).json()["total"] == 0


def test_team_stats_match_hand_calculation(client: TestClient, db: Session) -> None:
    _load(db)
    body = client.get(f"{API}/matches/{_match_id(client)}").json()
    home, away = body["stats"]
    assert home["team"]["name"] == "Home FC"
    pick = (
        "goals",
        "xg",
        "shots",
        "shots_on_target",
        "passes",
        "passes_completed",
        "pass_accuracy",
        "possession",
    )
    assert [home[k] for k in pick] == [2, 0.4, 2, 1, 2, 1, 50.0, 50.0]
    assert [away[k] for k in pick] == [1, 0.62, 2, 2, 2, 2, 100.0, 50.0]
    assert body["source"]["slug"] == "statsbomb" and "StatsBomb" in body["source"]["attribution"]
    assert body["referee"] == "A Referee"


def test_goals_include_own_goals_credited_to_the_right_team(
    client: TestClient, db: Session
) -> None:
    _load(db)
    goals = client.get(f"{API}/matches/{_match_id(client)}").json()["goals"]
    assert [
        (g["minute"], g["team"]["name"], g["scorer"]["name"], g["own_goal"], g["xg"]) for g in goals
    ] == [
        (10, "Home FC", "Nine", False, 0.35),
        (30, "Away FC", "A10", False, 0.5),
        (70, "Home FC", "A4", True, None),  # A4's own goal counts for Home FC
    ]


def test_lineups_starters_first_with_minutes(client: TestClient, db: Session) -> None:
    _load(db)
    home, away = client.get(f"{API}/matches/{_match_id(client)}").json()["lineups"]
    assert len(home["players"]) == 12 and sum(p["started"] for p in home["players"]) == 11
    assert home["players"][-1]["player"]["name"] == "H12" and home["players"][-1]["minutes"] == 30
    assert away["players"][-1] == {
        "player": away["players"][-1]["player"],
        "jersey_number": 12,
        "position": None,
        "started": False,
        "minutes": None,
        "positions": [],
        "cards": [],
    }


def test_shots_for_shot_map_exclude_shootouts(client: TestClient, db: Session) -> None:
    _load(db, shootout=True)
    detail = client.get(f"{API}/matches/{_match_id(client)}").json()
    assert detail["summary"] == "Home FC 2-1 Away FC (Home FC won 1-0 on penalties)"
    assert detail["stats"][0]["shots"] == 2  # shoot-out kicks are not match statistics
    shots = client.get(f"{API}/matches/{_match_id(client)}/shots").json()["shots"]
    assert [(s["player"]["name"], s["xg"], s["is_goal"], s["on_target"]) for s in shots] == [
        ("Nine", 0.35, True, True),
        ("A9", 0.12, False, True),
        ("A10", 0.5, True, True),
        ("H12", 0.05, False, False),
    ]
    assert (shots[0]["x"], shots[0]["y"]) == (108.0, 40.0)


def test_errors(client: TestClient) -> None:
    assert client.get(f"{API}/matches/999999").status_code == 404
    assert client.get(f"{API}/matches/999999/shots").status_code == 404
    assert client.get(f"{API}/matches/0").status_code == 422
    assert client.get(f"{API}/matches", params={"gender": "x"}).status_code == 422
