"""Read-only cricket tools (Cricsheet data). Only imports the cricket module."""

from typing import Any, Literal

from pydantic import Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.assistant.tools import Params, Tool
from app.cricket import analytics, repository, service, stats
from app.cricket.models import CricketMatch

Format = Literal["Test", "ODI", "T20I", "T20"]
Gender = Literal["male", "female"]
FORMAT_HELP = "Test, ODI, T20I (T20 internationals) or T20 (every T20, internationals and IPL)"


class SearchPlayers(Params):
    query: str = Field(min_length=2, max_length=60, description="Name or part of it")


class PlayerArgs(Params):
    player_id: int = Field(ge=1)
    format: Format | None = Field(None, description=FORMAT_HELP)


class LeaderArgs(Params):
    format: Format | None = Field(None, description=FORMAT_HELP)
    gender: Gender | None = None
    season: str | None = Field(None, max_length=10, description='e.g. "2023" or "2023/24"')
    team_id: int | None = Field(None, ge=1, description="Only innings for this team")
    min_innings: int = Field(
        1, ge=1, le=500, description="Qualification; use 10+ for average or strike-rate lists"
    )
    limit: int = Field(10, ge=1, le=25)


class BattingLeaderArgs(LeaderArgs):
    sort: Literal["runs", "average", "strike_rate", "sixes", "hundreds"] = "runs"


class BowlingLeaderArgs(LeaderArgs):
    sort: Literal["wickets", "average", "economy", "strike_rate", "five_wickets"] = "wickets"


class SearchTeams(Params):
    query: str = Field(min_length=2, max_length=60)
    gender: Gender | None = None


class TeamArgs(Params):
    team_id: int = Field(ge=1)
    format: Format | None = Field(None, description=FORMAT_HELP)


class HeadToHeadArgs(Params):
    team_id: int = Field(ge=1)
    opponent_id: int = Field(ge=1)
    format: Format | None = Field(None, description=FORMAT_HELP)


class FindMatches(Params):
    team_id: int | None = Field(None, ge=1)
    opponent_id: int | None = Field(None, ge=1, description="With team_id: only their meetings")
    format: Format | None = Field(None, description=FORMAT_HELP)
    gender: Gender | None = None
    season: str | None = Field(None, max_length=10)
    limit: int = Field(10, ge=1, le=25)


class MatchArgs(Params):
    match_id: int = Field(ge=1)


class SearchVenues(Params):
    query: str = Field(min_length=2, max_length=60)


class VenueArgs(Params):
    venue_id: int = Field(ge=1)
    format: Format | None = Field(None, description=FORMAT_HELP)


class NoArgs(Params):
    pass


def _coverage(db: Session, _: NoArgs) -> Any:
    fmt = stats.format_expr()
    rows = db.execute(
        select(
            fmt.label("format"),
            CricketMatch.gender,
            func.count(),
            func.min(CricketMatch.start_date),
            func.max(CricketMatch.start_date),
        ).group_by(fmt, CricketMatch.gender)
    ).all()
    return {
        "source": "Cricsheet ball-by-ball data (ODC-BY)",
        "note": "Club T20 cricket is the IPL only; T20 counts include T20Is. Archives start "
        "around 2002 for internationals and miss a few matches, so long careers can total "
        "slightly less than official records.",
        "by_format": [
            {"format": f, "gender": g, "matches": n, "first": str(a), "last": str(b)}
            for f, g, n, a, b in rows
        ],
    }


def _match(db: Session, a: MatchArgs) -> Any:
    detail = service.match_detail(db, a.match_id)
    card = service.scorecard(db, a.match_id)
    innings = [
        {
            "team": i.batting_team.name,
            "super_over": i.is_super_over or None,
            "score": f"{i.total}/{i.wickets} ({i.overs} ov)",
            "batting": [
                f"{b.name} {b.runs} ({b.balls}) {b.dismissal}"
                for b in i.batting
                if b.balls or b.runs
            ],
            "bowling": [f"{b.name} {b.overs}-{b.maidens}-{b.runs}-{b.wickets}" for b in i.bowling],
        }
        for i in card.innings
    ]
    return {
        "match": detail.model_dump(mode="json", exclude={"squads", "source"}, exclude_none=True),
        "innings": innings,
    }


def _matches(db: Session, a: FindMatches) -> Any:
    f = repository.MatchFilters(
        match_type=a.format,
        gender=a.gender,
        team_id=a.team_id,
        opponent_id=a.opponent_id,
        season=a.season,
    )
    rows, total = repository.list_matches(db, f, a.limit, 0)
    return {"total": total, "matches": service.summarize_matches(db, rows)}


def _filters(a: LeaderArgs) -> stats.StatsFilters:
    return stats.StatsFilters(
        match_type=a.format, gender=a.gender, season=a.season, team_id=a.team_id
    )


def _fmt(a: Any) -> str:
    return f" ({a.format})" if getattr(a, "format", None) else ""


TOOLS: list[Tool] = [
    Tool(
        "cricket_data_coverage",
        "Which cricket matches MatchIQ holds: formats, genders, match counts and date ranges. "
        "Use when a question may fall outside the data (old players, other leagues).",
        NoArgs,
        _coverage,
        "cricket",
        lambda a: "Checking cricket data coverage",
    ),
    Tool(
        "search_cricket_players",
        "Find cricket players by name. Names are as on scorecards (e.g. 'RG Sharma'), but "
        "other names also match ('Rohit Sharma'). Several people can share a name: results "
        "show each one's main team and match count. Returns ids for the other tools.",
        SearchPlayers,
        lambda db, a: analytics.search_players(db, a.query, 8),
        "cricket",
        lambda a: f"Searching cricket players: {a.query}",
    ),
    Tool(
        "get_cricket_player",
        "A cricketer's career: batting, bowling and fielding per format, teams, first and "
        "last match. Optionally limited to one format.",
        PlayerArgs,
        lambda db, a: analytics.player_profile(
            db, a.player_id, stats.StatsFilters(match_type=a.format)
        ),
        "cricket",
        lambda a: f"Reading cricket career{_fmt(a)}",
    ),
    Tool(
        "cricket_batting_leaders",
        "Top batters by runs, average, strike rate, sixes or hundreds, with filters.",
        BattingLeaderArgs,
        lambda db, a: analytics.batting_leaders(db, _filters(a), a.sort, a.min_innings, a.limit),
        "cricket",
        lambda a: f"Ranking batters by {a.sort}{_fmt(a)}",
    ),
    Tool(
        "cricket_bowling_leaders",
        "Top bowlers by wickets, average, economy, strike rate or five-wicket hauls.",
        BowlingLeaderArgs,
        lambda db, a: analytics.bowling_leaders(db, _filters(a), a.sort, a.min_innings, a.limit),
        "cricket",
        lambda a: f"Ranking bowlers by {a.sort}{_fmt(a)}",
    ),
    Tool(
        "search_cricket_teams",
        "Find cricket teams (national sides and IPL franchises) by name; returns ids.",
        SearchTeams,
        lambda db, a: [
            {"id": t.id, "name": t.name, "gender": t.gender}
            for t in repository.list_teams(db, a.gender, a.query)
        ],
        "cricket",
        lambda a: f"Searching cricket teams: {a.query}",
    ),
    Tool(
        "get_cricket_team",
        "A cricket team's record per format, most-played opponents, top batters and bowlers.",
        TeamArgs,
        lambda db, a: analytics.team_profile(db, a.team_id, a.format),
        "cricket",
        lambda a: f"Reading cricket team record{_fmt(a)}",
    ),
    Tool(
        "cricket_head_to_head",
        "Results between two cricket teams (won, lost, tied, drawn, no result).",
        HeadToHeadArgs,
        lambda db, a: analytics.head_to_head(db, a.team_id, a.opponent_id, a.format),
        "cricket",
        lambda a: f"Comparing two cricket teams head to head{_fmt(a)}",
    ),
    Tool(
        "find_cricket_matches",
        "List cricket matches (most recent first) with result, venue and date.",
        FindMatches,
        _matches,
        "cricket",
        lambda a: f"Finding cricket matches{_fmt(a)}",
    ),
    Tool(
        "get_cricket_match",
        "One cricket match: result, toss, venue and a compact scorecard per innings.",
        MatchArgs,
        _match,
        "cricket",
        lambda a: "Reading a cricket scorecard",
    ),
    Tool(
        "search_cricket_venues",
        "Find cricket grounds by name or city; returns ids and match counts.",
        SearchVenues,
        lambda db, a: analytics.list_venues(db, a.query, 10),
        "cricket",
        lambda a: f"Searching cricket grounds: {a.query}",
    ),
    Tool(
        "get_cricket_venue",
        "A cricket ground's records: average scores per format, results batting first, "
        "highest totals and top performers there.",
        VenueArgs,
        lambda db, a: analytics.venue_profile(db, a.venue_id, a.format),
        "cricket",
        lambda a: f"Reading ground records{_fmt(a)}",
    ),
]
