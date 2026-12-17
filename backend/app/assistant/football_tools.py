"""Read-only football tools (StatsBomb Open Data). Only imports the football module."""

from typing import Any, Literal

from pydantic import Field
from sqlalchemy.orm import Session

from app.assistant.tools import Params, Tool
from app.football import analytics, service

Gender = Literal["male", "female"]
SEASON_HELP = "A competition season id from list_football_competitions (e.g. World Cup 2022)"


class NoArgs(Params):
    pass


class SearchPlayers(Params):
    query: str = Field(min_length=2, max_length=60, description="Known name or full name")


class PlayerArgs(Params):
    player_id: int = Field(ge=1)
    season_id: int | None = Field(None, ge=1, description=SEASON_HELP)


class LeaderArgs(Params):
    sort: Literal[analytics.SORTS] = "goals"  # type: ignore[valid-type]
    season_id: int | None = Field(None, ge=1, description=SEASON_HELP)
    gender: Gender | None = None
    team_id: int | None = Field(None, ge=1)
    min_minutes: int | None = Field(
        None, ge=0, le=10_000, description="Default 270 for per-90 sorts, 0 otherwise"
    )
    limit: int = Field(10, ge=1, le=25)


class SearchTeams(Params):
    query: str = Field(min_length=2, max_length=60)
    gender: Gender | None = None


class TeamArgs(Params):
    team_id: int = Field(ge=1)
    season_id: int | None = Field(None, ge=1, description=SEASON_HELP)


class SeasonArgs(Params):
    season_id: int = Field(ge=1, description=SEASON_HELP)


class FindMatches(Params):
    team_id: int | None = Field(None, ge=1)
    season_id: int | None = Field(None, ge=1, description=SEASON_HELP)
    limit: int = Field(10, ge=1, le=25)


class MatchArgs(Params):
    match_id: int = Field(ge=1)


def _player(db: Session, a: PlayerArgs) -> Any:
    p = analytics.player_profile(db, a.player_id, analytics.PlayerFilters(season_id=a.season_id))
    # The ten most recent matches are plenty for an answer; totals cover the rest.
    return p.model_copy(update={"matches": p.matches[:10]})


def _leaders(db: Session, a: LeaderArgs) -> Any:
    f = analytics.PlayerFilters(season_id=a.season_id, gender=a.gender, team_id=a.team_id)
    return analytics.leaders(db, f, a.sort, a.min_minutes, a.limit)


def _tournament(db: Session, a: SeasonArgs) -> Any:
    t = analytics.season_overview(db, a.season_id)

    def top(rows: list[Any]) -> list[str]:
        return [f"{r.rank}. {r.player.name} ({r.team.name}) {r.value:g}" for r in rows[:5]]

    def score(m: Any) -> str:
        pens = (
            f" (pens {m.home_penalties}-{m.away_penalties})" if m.home_penalties is not None else ""
        )
        return f"{m.home_team.name} {m.home_score}-{m.away_score} {m.away_team.name}{pens}"

    return {
        "competition": f"{t.competition.name} {t.season.name}",
        "matches": t.matches,
        "goals": t.goals,
        "goals_per_match": t.goals_per_match,
        "complete": t.complete,
        "coverage_note": t.coverage_note,
        "tables": {
            g.name: [
                f"{r.position}. {r.team.name} P{r.played} W{r.won} D{r.drawn} L{r.lost} "
                f"GF{r.goals_for} GA{r.goals_against} Pts{r.points}"
                for r in g.standings
            ]
            for g in t.groups
        },
        "table_ranking_note": "Points, goal difference, goals scored; no further tie-breakers. "
        "Groups are lettered where StatsBomb gives letters, otherwise numbered by first match.",
        "knockout": {r.stage: [score(m) for m in r.matches] for r in t.knockout},
        "top_scorers": top(t.top_scorers),
        "top_assists": top(t.top_assists),
        "top_xg": top(t.top_xg),
    }


def _matches(db: Session, a: FindMatches) -> Any:
    f = service.MatchFilters(team_id=a.team_id, season_id=a.season_id)
    rows, total = service.list_matches(db, f, a.limit, 0)
    return {"total": total, "matches": rows}


TOOLS: list[Tool] = [
    Tool(
        "list_football_competitions",
        "Every football competition season MatchIQ holds (StatsBomb Open Data), with season "
        "ids and match counts. Call this first for football questions: it is also the full "
        "extent of the football data.",
        NoArgs,
        lambda db, a: service.list_competitions(db),
        "football",
        lambda a: "Checking which football tournaments are available",
    ),
    Tool(
        "search_football_players",
        "Find football players by known name ('Messi') or full name; returns ids, main team "
        "and appearances.",
        SearchPlayers,
        lambda db, a: analytics.search_players(db, a.query, 8),
        "football",
        lambda a: f"Searching football players: {a.query}",
    ),
    Tool(
        "get_football_player",
        "A footballer's totals and per-90 rates (goals, xG, assists, key passes, passing, "
        "dribbles, tackles, cards), per competition, and recent matches.",
        PlayerArgs,
        _player,
        "football",
        lambda a: "Reading football player statistics",
    ),
    Tool(
        "football_leaders",
        "Football leaderboards: totals (goals, assists, xG, shots, key passes, tackles...) "
        "or per-90 rates, optionally for one competition season.",
        LeaderArgs,
        _leaders,
        "football",
        lambda a: f"Ranking football players by {a.sort.replace('_', ' ')}",
    ),
    Tool(
        "search_football_teams",
        "Find football teams by name; returns ids.",
        SearchTeams,
        lambda db, a: [
            {"id": t.id, "name": t.name, "gender": t.gender}
            for t in service.list_teams(db, a.gender, a.query)
        ],
        "football",
        lambda a: f"Searching football teams: {a.query}",
    ),
    Tool(
        "get_football_team",
        "A football team's record per competition (with xG for and against), matches and "
        "top players.",
        TeamArgs,
        lambda db, a: analytics.team_profile(db, a.team_id, a.season_id),
        "football",
        lambda a: "Reading football team record",
    ),
    Tool(
        "get_football_tournament",
        "One competition season: group tables, knockout results, goals and top players.",
        SeasonArgs,
        _tournament,
        "football",
        lambda a: "Reading tournament tables and results",
    ),
    Tool(
        "find_football_matches",
        "List football matches (most recent first) with scores and stages.",
        FindMatches,
        _matches,
        "football",
        lambda a: "Finding football matches",
    ),
    Tool(
        "get_football_match",
        "One football match: score, team statistics (xG, shots, possession...), goals and "
        "lineups with minutes played.",
        MatchArgs,
        lambda db, a: service.match_detail(db, a.match_id),
        "football",
        lambda a: "Reading a football match report",
    ),
]
