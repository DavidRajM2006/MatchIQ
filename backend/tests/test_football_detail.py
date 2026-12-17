"""Every detail of the source data: managers, formations, countries, position spells, cards,
the timeline, the event explorer with each event's full fields, freeze frames and 360."""

from typing import Any

from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import TypeAdapter
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.football.coverage import season_coverage
from app.football.ingest.loader import Resolver, get_or_create_source, load_match
from app.football.ingest.schema import CompetitionSeason, Event, Frame360, Match, TeamLineup
from app.football.models import FootballMatch
from app.shared.models import Team, Venue
from tests import football_factory as ff

API = "/api/v1/football"


def _load(db: Session, *, frames: bool = True, **match: Any) -> str:
    result = load_match(
        db,
        Resolver(db, get_or_create_source(db)),
        CompetitionSeason.model_validate(ff.competition_season()),
        Match.model_validate(ff.match(**match)),
        TypeAdapter(list[TeamLineup]).validate_python(ff.lineups()),
        TypeAdapter(list[Event]).validate_python(ff.events()),
        TypeAdapter(list[Frame360]).validate_python(ff.frames()) if frames else None,
    )
    db.commit()
    return result


def _match_id(client: TestClient) -> int:
    return int(client.get(f"{API}/matches").json()["items"][0]["id"])


def test_match_metadata_managers_and_formations(client: TestClient, db: Session) -> None:
    _load(db)
    d = client.get(f"{API}/matches/{_match_id(client)}").json()
    assert (d["referee"], d["referee_country"], d["venue_country"]) == (
        "A Referee",
        "Refland",
        "Homeland",
    )
    assert d["has_360"] is True and d["event_count"] == len(ff.events())
    home, away = d["teams"]
    assert (home["formation"], away["formation"]) == ("433", "442")
    assert home["managers"] == [
        {
            "id": home["managers"][0]["id"],
            "name": "Boss H",
            "full_name": "Boss Home Full",
            "country": "Homeland",
        }
    ]
    assert [m["name"] for m in away["managers"]] == ["Boss A"]
    assert db.scalars(select(Team.country).where(Team.name == "Home FC")).one() == "Homeland"
    assert db.scalars(select(Venue.country)).one() == "Homeland"
    fm = db.scalars(select(FootballMatch)).one()
    assert fm.shot_fidelity_version == "2" and fm.xy_fidelity_version is None


def test_position_spells_and_cards_in_lineups(client: TestClient, db: Session) -> None:
    _load(db)
    home, away = client.get(f"{API}/matches/{_match_id(client)}").json()["lineups"]
    h11 = next(p for p in home["players"] if p["player"]["name"] == "H11")
    assert h11["positions"] == [
        {
            "position": "Midfield",
            "from_clock": "00:00",
            "to_clock": "60:00",
            "from_period": 1,
            "to_period": 2,
            "start_reason": "Starting XI",
            "end_reason": None,
        }
    ]
    a4 = next(p for p in away["players"] if p["player"]["name"] == "A4")
    assert a4["cards"] == [
        {"card_type": "Yellow Card", "reason": None, "period": 2, "clock": "70:30"}
    ]


def test_timeline_orders_goals_cards_and_subs(client: TestClient, db: Session) -> None:
    _load(db)
    timeline = client.get(f"{API}/matches/{_match_id(client)}").json()["timeline"]
    assert [
        (
            t["minute"],
            t["kind"],
            t["player"]["name"] if t["player"] else None,
            t["other"]["name"] if t["other"] else None,
            t["detail"],
        )
        for t in timeline
    ] == [
        (10, "goal", "Nine", None, None),
        (30, "goal", "A10", None, None),
        (60, "sub", "H11", "H12", "Tactical"),
        (70, "own_goal", "A4", None, None),
        (70, "yellow_card", "A4", None, None),
    ]


def test_team_stats_include_defensive_and_discipline(client: TestClient, db: Session) -> None:
    _load(db)
    home, away = client.get(f"{API}/matches/{_match_id(client)}").json()["stats"]
    assert (home["tackles_won"], home["dribbles_completed"], home["interceptions"]) == (1, 1, 0)
    assert (away["interceptions"], away["yellow_cards"], away["saves"]) == (1, 1, 0)


def test_events_keep_every_source_field(client: TestClient, db: Session) -> None:
    _load(db)
    mid = _match_id(client)
    page = client.get(f"{API}/matches/{mid}/events", params={"limit": 3}).json()
    assert page["total"] == len(ff.events()) and len(page["items"]) == 3
    assert page["types"]["Pass"] == 4 and page["types"]["Shot"] == 4
    assert page["items"][0]["details"]["tactics"]["formation"] == 433

    shots = client.get(f"{API}/matches/{mid}/events", params={"type": "Shot"}).json()["items"]
    first = shots[0]
    assert (first["idx"], first["player"]["name"], first["position"]) == (
        6,
        "Nine",
        "Center Forward",
    )
    assert first["has_360"] is True
    assert first["details"]["shot"]["statsbomb_xg"] == 0.35
    assert first["details"]["timestamp"] == "00:00:00.000"

    second_half = client.get(f"{API}/matches/{mid}/events", params={"period": 2}).json()
    assert {e["period"] for e in second_half["items"]} == {2}
    bad = client.get(f"{API}/matches/{mid}/events", params={"limit": 0})
    assert bad.status_code == 422


def test_360_frame(client: TestClient, db: Session) -> None:
    _load(db)
    mid = _match_id(client)
    frame = client.get(f"{API}/matches/{mid}/events/4/360").json()
    assert frame["event_type"] == "Pass" and frame["team"]["name"] == "Home FC"
    assert frame["visible_area"][:2] == [[50.0, 0.0], [90.0, 0.0]]
    assert frame["players"] == [
        {
            "x": 60.0,
            "y": 40.0,
            "teammate": True,
            "keeper": False,
            "actor": True,
            "player": None,
            "position": None,
        },
        {
            "x": 65.0,
            "y": 35.5,
            "teammate": False,
            "keeper": False,
            "actor": False,
            "player": None,
            "position": None,
        },
    ]
    assert client.get(f"{API}/matches/{mid}/events/5/360").status_code == 404


def test_shot_freeze_frame_names_players(client: TestClient, db: Session) -> None:
    _load(db)
    shots = client.get(f"{API}/matches/{_match_id(client)}/shots").json()["shots"]
    frame = shots[0]["freeze_frame"]
    assert [(f["player"]["name"], f["keeper"], f["teammate"]) for f in frame] == [
        ("A1", True, False),
        ("A5", False, False),
    ]
    assert shots[1]["freeze_frame"] is None


def test_adding_360_later_reimports(db: Session) -> None:
    assert _load(db, frames=False) == "inserted"
    assert _load(db, frames=False) == "unchanged"
    assert _load(db) == "updated"  # the 360 file arrived: import again to store it
    assert db.scalars(select(FootballMatch.has_360)).one() is True


def test_group_letters_name_group_tables(client: TestClient, db: Session) -> None:
    _load(
        db,
        competition_stage={"id": 10, "name": "Group Stage"},
        home_team={**ff.match()["home_team"], "home_team_group": "C"},
    )
    season_id = client.get(f"{API}/competitions").json()[0]["seasons"][0]["id"]
    overview = client.get(f"{API}/seasons/{season_id}").json()
    assert [(g["name"], g["stage"]) for g in overview["groups"]] == [("Group C", "Group Stage")]
    assert overview["complete"] is False
    assert overview["coverage_note"] == "Only 1 selected match is in StatsBomb's open data."


def test_league_stage_gets_a_table(client: TestClient, db: Session) -> None:
    _load(db, competition_stage={"id": 1, "name": "Regular Season"})
    season_id = client.get(f"{API}/competitions").json()[0]["seasons"][0]["id"]
    overview = client.get(f"{API}/seasons/{season_id}").json()
    [table] = overview["groups"]
    assert table["name"] == "Regular Season" and overview["knockout"] == []
    assert [(r["team"]["name"], r["points"]) for r in table["standings"]] == [
        ("Home FC", 3),
        ("Away FC", 0),
    ]
    # both teams met once; a double round robin needs two matches
    assert overview["coverage_note"] == "1 of the 2 league fixtures are in StatsBomb's open data."


def test_coverage_rules() -> None:
    names = {1: "Barcelona"}
    one_team = [(1, 2, "Regular Season"), (3, 1, "Regular Season"), (1, 4, "Regular Season")]
    assert season_coverage(one_team, names).note == (
        "Only Barcelona's matches are in StatsBomb's open data (3 matches)."
    )
    league = [(h, a, "Regular Season") for h in (1, 2, 3) for a in (1, 2, 3) if h != a]
    assert season_coverage(league, names).complete is True
    groups = [(i, i + 1, "Group Stage") for i in range(30)] + [(1, 2, "Final")]
    assert season_coverage(groups, names).complete is True
    assert season_coverage([], names).complete is False


def test_event_explorer_can_be_turned_off(client: TestClient, db: Session) -> None:
    """On a public server the raw-event endpoints are switched off (StatsBomb licence)."""
    _load(db)
    mid = _match_id(client)
    app: FastAPI = client.app  # type: ignore[assignment]
    app.dependency_overrides[get_settings] = lambda: Settings(
        database_url="sqlite://", football_event_explorer=False
    )
    r = client.get(f"{API}/matches/{mid}/events")
    assert r.status_code == 403
    assert r.json()["detail"] == "The football event explorer is turned off on this server."
    assert client.get(f"{API}/matches/{mid}/events/4/360").status_code == 403
    assert client.get(f"{API}/matches/{mid}").json()["event_explorer"] is False
    shots = client.get(f"{API}/matches/{mid}/shots").json()["shots"]
    assert all(s["freeze_frame"] is None for s in shots)


def test_teams_are_matched_by_id_not_name(client: TestClient, db: Session) -> None:
    """The match list may name a team differently from the events and lineups (StatsBomb
    renames clubs, e.g. Hyderabad -> SC Delhi): the team id decides."""
    home = {**ff.match()["home_team"], "home_team_name": "Home FC Renamed"}
    assert _load(db, home_team=home) == "inserted"
    d = client.get(f"{API}/matches/{_match_id(client)}").json()
    assert d["home_team"]["name"] == "Home FC Renamed" and d["home_score"] == 2
    assert d["lineups"][0]["team"]["name"] == "Home FC Renamed"
    assert d["teams"][0]["formation"] == "433"
