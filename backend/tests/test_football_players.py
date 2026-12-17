"""Football player statistics, leaderboards, teams and tournament tables.

Expected numbers are worked out by hand from the INVENTED match in football_factory.py
(Home FC 2-1 Away FC; see its docstring). A second invented match is the same match
played again a day later with the teams swapped round (Away FC at home), so totals
double and per-90 rates stay the same.
"""

from datetime import date
from typing import Any

import pytest
from fastapi.testclient import TestClient
from pydantic import TypeAdapter
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.football.analytics import _groups, standings
from app.football.ingest.loader import Resolver, get_or_create_source, load_match
from app.football.ingest.schema import CompetitionSeason, Event, Match, TeamLineup
from app.football.models import FootballMatch, FootballPlayerMatch
from app.football.player_stats import player_match_lines
from app.shared.models import Person
from tests import football_factory as ff

API = "/api/v1/football"


def _load(db: Session, *, shootout: bool = False, **match: Any) -> None:
    load_match(
        db,
        Resolver(db, get_or_create_source(db)),
        CompetitionSeason.model_validate(ff.competition_season()),
        Match.model_validate(ff.match(**match)),
        TypeAdapter(list[TeamLineup]).validate_python(ff.lineups()),
        TypeAdapter(list[Event]).validate_python(
            ff.events(shootout=shootout, match_id=match.get("match_id", 5001))
        ),
    )
    db.commit()


def _pid(db: Session, name: str) -> int:
    return int(db.scalars(select(Person.id).where(Person.name == name)).one())


# ------------------------------------------------------------------ per-match lines (pure)


def test_player_match_lines_match_hand_calculation() -> None:
    lines = player_match_lines(
        TypeAdapter(list[TeamLineup]).validate_python(ff.lineups()),
        TypeAdapter(list[Event]).validate_python(ff.events(shootout=True)),
    )
    h9, a1, a4, a9, a10 = lines[109], lines[201], lines[204], lines[209], lines[210]
    assert (h9.goals, h9.shots, h9.shots_on_target, h9.xg, h9.npxg) == (1, 1, 1, 0.35, 0.35)
    # A1: two completed passes, one a shot assist, one a goal-assist cross
    assert (a1.passes, a1.passes_completed, a1.key_passes, a1.assists, a1.crosses) == (
        2,
        2,
        2,
        1,
        1,
    )
    assert (a9.shots, a9.shots_on_target, a9.goals) == (1, 1, 0)
    assert (a10.goals, a10.xg) == (1, 0.5)
    assert (a4.own_goals, a4.goals, a4.yellow_cards) == (1, 0, 1)
    assert (lines[104].tackles, lines[104].tackles_won) == (1, 1)
    assert (lines[110].dribbles, lines[110].dribbles_completed) == (1, 1)
    assert lines[205].interceptions == 1
    assert (lines[102].passes, lines[102].passes_completed) == (1, 0)
    assert (lines[112].shots, lines[112].shots_on_target, lines[112].xg) == (1, 0, 0.05)


def test_penalty_goals_count_and_shootout_kicks_do_not() -> None:
    events = ff.events(shootout=True)
    events[5]["shot"]["type"] = {"id": 88, "name": "Penalty"}  # H9's goal becomes a penalty
    lines = player_match_lines(
        TypeAdapter(list[TeamLineup]).validate_python(ff.lineups()),
        TypeAdapter(list[Event]).validate_python(events),
    )
    h9 = lines[109]
    assert (h9.goals, h9.penalty_goals, h9.shots, h9.xg, h9.npxg) == (1, 1, 1, 0.35, 0.0)


def test_second_yellow_is_a_yellow_and_a_red() -> None:
    lineups = ff.lineups()
    lineups[0]["lineup"][3]["cards"] = [
        {"card_type": "Yellow Card"},
        {"card_type": "Second Yellow"},
    ]
    lines = player_match_lines(TypeAdapter(list[TeamLineup]).validate_python(lineups), [])
    assert (lines[104].yellow_cards, lines[104].red_cards) == (2, 1)


# ------------------------------------------------------------------ import: names, rows


def test_known_names_full_names_and_country(client: TestClient, db: Session) -> None:
    _load(db)
    nine = db.scalars(select(Person).where(Person.name == "Nine")).one()
    assert (nine.full_name, nine.country) == ("H9", "Homeland")
    [hit] = client.get(f"{API}/players", params={"q": "H9"}).json()  # full name finds him
    assert (hit["name"], hit["full_name"], hit["country"], hit["team"]) == (
        "Nine",
        "H9",
        "Homeland",
        "Home FC",
    )
    assert client.get(f"{API}/players", params={"q": "nin"}).json()[0]["id"] == nine.id


def test_one_row_per_lineup_player(db: Session) -> None:
    _load(db)
    rows = db.scalars(select(FootballPlayerMatch)).all()
    assert len(rows) == 24  # 12 per side, including the unused substitute
    unused = next(r for r in rows if r.person_id == _pid(db, "A12"))
    assert (unused.minutes, unused.started) == (None, False)


# ------------------------------------------------------------------ API: players


def test_player_profile_totals_per90_and_matches(client: TestClient, db: Session) -> None:
    _load(db)
    _load(db, match_id=5002, match_date="2030-06-02", last_updated="2030-06-03T00:00:00.000")
    body = client.get(f"{API}/players/{_pid(db, 'A1')}").json()
    t = body["totals"]
    assert (t["appearances"], t["starts"], t["minutes"]) == (2, 2, 180)
    assert (t["assists"], t["key_passes"], t["passes"], t["pass_accuracy"]) == (2, 4, 4, 100.0)
    assert t["per90"]["assists"] == 1.0  # 2 assists in 180 minutes
    [season] = body["seasons"]
    assert (season["competition"]["name"], season["team"]["name"], season["appearances"]) == (
        "Invented Cup",
        "Away FC",
        2,
    )
    assert [m["score"] for m in body["matches"]] == ["1-2", "1-2"]
    assert body["matches"][0]["match_date"] == "2030-06-02"

    sub = client.get(f"{API}/players/{_pid(db, 'H12')}").json()["totals"]
    assert (sub["appearances"], sub["starts"], sub["minutes"]) == (2, 0, 60)
    unused = client.get(f"{API}/players/{_pid(db, 'A12')}").json()["totals"]
    assert (unused["appearances"], unused["minutes"], unused["per90"]) == (0, 0, None)


def test_player_shots_for_shot_map(client: TestClient, db: Session) -> None:
    _load(db, shootout=True)
    shots = client.get(f"{API}/players/{_pid(db, 'Nine')}/shots").json()
    assert [(s["xg"], s["is_goal"]) for s in shots] == [(0.35, True)]  # shoot-out kick left out


# ------------------------------------------------------------------ API: leaderboards


def test_leaders_sorting_ranks_and_minimum_minutes(client: TestClient, db: Session) -> None:
    _load(db)
    goals = client.get(f"{API}/leaders", params={"sort": "goals"}).json()
    assert [(r["rank"], r["player"]["name"], r["value"]) for r in goals] == [
        (1, "A10", 1.0),
        (1, "Nine", 1.0),
    ]
    assert goals[1]["team"]["name"] == "Home FC"
    xg = client.get(f"{API}/leaders", params={"sort": "xg"}).json()
    assert [r["player"]["name"] for r in xg] == ["A10", "Nine", "A9", "H12"]
    # Per-90 lists need 270 minutes by default: one 90-minute match is not enough.
    assert client.get(f"{API}/leaders", params={"sort": "goals_per90"}).json() == []
    rate = client.get(f"{API}/leaders", params={"sort": "goals_per90", "min_minutes": 90}).json()
    assert rate[0]["value"] == 1.0  # 1 goal in 90 minutes
    assert client.get(f"{API}/leaders", params={"sort": "nonsense"}).status_code == 400


# ------------------------------------------------------------------ API: teams, seasons


def test_team_record_counts_shootouts_as_draws(client: TestClient, db: Session) -> None:
    _load(db)
    _load(
        db,
        shootout=True,
        match_id=5002,
        match_date="2030-06-05",
        last_updated="2030-06-06T00:00:00.000",
        home_score=2,
        away_score=1,
    )
    home_id = client.get(f"{API}/matches").json()["items"][0]["home_team"]["id"]
    body = client.get(f"{API}/teams/{home_id}").json()
    [rec] = body["records"]
    assert (rec["played"], rec["won"], rec["drawn"], rec["lost"]) == (2, 2, 0, 0)
    assert (rec["goals_for"], rec["goals_against"]) == (4, 2)
    assert (rec["xg_for"], rec["xg_against"]) == (0.8, 1.24)
    assert (rec["shootouts_won"], rec["shootouts_lost"]) == (1, 0)
    assert body["top_scorers"][0]["player"]["name"] == "Nine"
    assert client.get(f"{API}/teams/999999").status_code == 404


def _m(mid: int, home: int, away: int, hs: int, as_: int, day: int) -> FootballMatch:
    return FootballMatch(
        id=mid,
        home_team_id=home,
        away_team_id=away,
        home_score=hs,
        away_score=as_,
        match_date=date(2030, 6, day),
        stage="Group Stage",
    )


def test_group_tables_points_goal_difference_goals() -> None:
    names = {1: "A", 2: "B", 3: "C", 4: "D", 5: "E", 6: "F"}
    group1 = [
        _m(1, 1, 2, 2, 0, 3),
        _m(2, 3, 4, 1, 1, 3),
        _m(3, 1, 3, 0, 1, 7),
        _m(4, 2, 4, 3, 0, 7),
        _m(5, 1, 4, 1, 0, 11),
        _m(6, 2, 3, 1, 1, 11),
    ]
    group2 = [_m(7, 5, 6, 0, 0, 1)]  # starts first, so it is "Group 1"
    groups = _groups(group1 + group2)
    assert [sorted({m.home_team_id for m in g} | {m.away_team_id for m in g}) for g in groups] == [
        [5, 6],
        [1, 2, 3, 4],
    ]
    table = standings(group1, names)
    # C: 1W 2D = 5 pts; A: 2W 1L = 6 pts (GD +2); B: 1W 1D 1L = 4 (GD +1); D: 1D 2L = 1
    assert [(s.team.name, s.points, s.goal_difference, s.goals_for) for s in table] == [
        ("A", 6, 2, 3),
        ("C", 5, 1, 3),
        ("B", 4, 1, 4),
        ("D", 1, -4, 1),
    ]
    assert [s.position for s in table] == [1, 2, 3, 4]


def test_season_overview(client: TestClient, db: Session) -> None:
    _load(db)  # stage "Final" in the factory
    season_id = client.get(f"{API}/matches").json()["items"][0]["season"]["id"]
    resp = client.get(f"{API}/seasons/{season_id}")
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert (body["matches"], body["goals"], body["goals_per_match"]) == (1, 3, 3.0)
    assert body["groups"] == []
    assert [(k["stage"], len(k["matches"])) for k in body["knockout"]] == [("Final", 1)]
    assert {r["player"]["name"] for r in body["top_scorers"]} == {"Nine", "A10"}
    assert body["top_assists"][0]["player"]["name"] == "A1"
    assert body["competition"]["seasons"] == [
        {"id": season_id, "name": "2030", "matches": 1, "complete": False}
    ]
    assert client.get(f"{API}/seasons/999999").status_code == 404


@pytest.mark.parametrize(
    "path",
    ["/players/999999", "/players/999999/shots"],
)
def test_unknown_player_is_404(client: TestClient, path: str) -> None:
    assert client.get(f"{API}{path}").status_code == 404
