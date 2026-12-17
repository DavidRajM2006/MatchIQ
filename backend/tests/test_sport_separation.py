"""Cricket and football share the people, team and venue tables (app.shared.models).

Every endpoint that takes such an id must only answer for its own sport: a footballer
is "not found" in the cricket section, a cricket ground is not a football venue, and so on.
One invented match of each sport is loaded into the same database.
"""

from typing import Any

import pytest
from fastapi.testclient import TestClient
from pydantic import TypeAdapter
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.cricket.ingest import loader as cricket_loader
from app.cricket.ingest.schema import MatchFile
from app.cricket.models import CricketMatch, CricketMatchPlayer
from app.football.ingest import loader as football_loader
from app.football.ingest.schema import CompetitionSeason, Event, Match, TeamLineup
from app.football.models import FootballMatch, FootballPlayerMatch
from app.shared.models import Team
from tests import football_factory as ff
from tests.cricket_factory import synthetic_match


@pytest.fixture
def ids(db: Session) -> dict[str, Any]:
    cricket_loader.load_match(
        db,
        cricket_loader.Resolver(db, cricket_loader.get_or_create_source(db)),
        "syn-1",
        MatchFile.model_validate(synthetic_match()),
    )
    football_loader.load_match(
        db,
        football_loader.Resolver(db, football_loader.get_or_create_source(db)),
        CompetitionSeason.model_validate(ff.competition_season()),
        Match.model_validate(ff.match()),
        TypeAdapter(list[TeamLineup]).validate_python(ff.lineups()),
        TypeAdapter(list[Event]).validate_python(ff.events()),
    )
    db.commit()

    def teams(sport: str) -> list[int]:
        return list(db.scalars(select(Team.id).where(Team.sport == sport).order_by(Team.id)))

    return {
        "cricket_teams": teams("cricket"),
        "football_teams": teams("football"),
        "cricketer": db.scalars(select(CricketMatchPlayer.person_id)).first(),
        "footballer": db.scalars(select(FootballPlayerMatch.person_id)).first(),
        "cricket_venue": db.scalars(select(CricketMatch.venue_id)).first(),
        "football_venue": db.scalars(select(FootballMatch.venue_id)).first(),
    }


def test_both_sports_are_loaded(ids: dict[str, Any]) -> None:
    assert len(ids["cricket_teams"]) == 2 and len(ids["football_teams"]) == 2
    assert ids["cricketer"] and ids["footballer"] and ids["cricket_venue"]
    assert ids["football_venue"]


def test_cricket_section_rejects_football_ids(client: TestClient, ids: dict[str, Any]) -> None:
    api = "/api/v1/cricket"
    a, b = ids["football_teams"]
    p = ids["footballer"]
    for path in (
        f"/players/{p}",
        f"/players/{p}/innings",
        f"/teams/{a}",
        f"/teams/{a}/head-to-head?opponent_id={b}",
        f"/venues/{ids['football_venue']}",
        f"/venues/{ids['football_venue']}?match_type=T20",
    ):
        assert client.get(api + path).status_code == 404, path
    assert client.get(f"{api}/players", params={"q": "Nine"}).json() == []
    assert client.get(f"{api}/teams", params={"q": "FC"}).json() == []


def test_football_section_rejects_cricket_ids(client: TestClient, ids: dict[str, Any]) -> None:
    api = "/api/v1/football"
    p = ids["cricketer"]
    for path in (f"/players/{p}", f"/players/{p}/shots", f"/teams/{ids['cricket_teams'][0]}"):
        assert client.get(api + path).status_code == 404, path
    assert client.get(f"{api}/players", params={"q": "B1"}).json() == []
    assert client.get(f"{api}/teams", params={"q": "XI"}).json() == []


def test_own_sport_still_works(client: TestClient, ids: dict[str, Any]) -> None:
    a, b = ids["cricket_teams"]
    assert client.get(f"/api/v1/cricket/teams/{a}/head-to-head?opponent_id={b}").status_code == 200
    assert client.get(f"/api/v1/cricket/venues/{ids['cricket_venue']}").status_code == 200
    assert client.get(f"/api/v1/football/players/{ids['footballer']}/shots").status_code == 200
