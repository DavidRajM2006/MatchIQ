from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, Path, Query
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.errors import AppError
from app.core.pagination import Page, PageParams, page_params
from app.cricket import analytics, service
from app.cricket import repository as repo
from app.cricket.schemas import (
    BattingLeader,
    BowlingLeader,
    HeadToHead,
    MatchDetail,
    MatchProgression,
    MatchSummary,
    PlayerInnings,
    PlayerProfile,
    PlayerSearchResult,
    Scorecard,
    TeamProfile,
    TeamRead,
    VenueListItem,
    VenueProfile,
)
from app.cricket.stats import StatsFilters

router = APIRouter(prefix="/cricket", tags=["cricket"])

MatchId = Path(ge=1, le=2**31 - 1)


@router.get("/matches", response_model=Page[MatchSummary])
def list_matches(
    match_type: str | None = Query(None, max_length=10, examples=["T20"]),
    gender: str | None = Query(None, max_length=20, examples=["female"]),
    team_id: int | None = Query(None, ge=1),
    opponent_id: int | None = Query(None, ge=1, description="requires team_id"),
    season: str | None = Query(None, max_length=20, examples=["2024/25"]),
    date_from: date | None = None,
    date_to: date | None = None,
    page: PageParams = Depends(page_params),
    db: Session = Depends(get_db),
) -> Page[MatchSummary]:
    """Matches, newest first. All filters are optional and combine with AND."""
    filters = repo.MatchFilters(
        match_type=match_type,
        gender=gender,
        team_id=team_id,
        season=season,
        opponent_id=opponent_id,
        date_from=date_from,
        date_to=date_to,
    )
    rows, total = repo.list_matches(db, filters, page.limit, page.offset)
    return Page(
        items=service.summarize_matches(db, rows),
        total=total,
        limit=page.limit,
        offset=page.offset,
    )


@router.get("/matches/{match_id}", response_model=MatchDetail)
def get_match(match_id: int = MatchId, db: Session = Depends(get_db)) -> MatchDetail:
    return service.match_detail(db, match_id)


@router.get("/matches/{match_id}/scorecard", response_model=Scorecard)
def get_scorecard(match_id: int = MatchId, db: Session = Depends(get_db)) -> Scorecard:
    """Batting and bowling cards, derived from ball-by-ball data."""
    return service.scorecard(db, match_id)


@router.get("/teams", response_model=list[TeamRead])
def list_teams(
    gender: str | None = Query(None, max_length=20),
    q: str | None = Query(None, min_length=2, max_length=50, description="name contains"),
    db: Session = Depends(get_db),
) -> list[TeamRead]:
    return [TeamRead(id=t.id, name=t.name, gender=t.gender) for t in repo.list_teams(db, gender, q)]


@router.get("/seasons", response_model=list[str])
def list_seasons(
    match_type: str | None = Query(None, max_length=10),
    gender: str | None = Query(None, max_length=20),
    db: Session = Depends(get_db),
) -> list[str]:
    """Seasons that have at least one imported match (for filter dropdowns)."""
    return repo.list_seasons(db, match_type, gender)


# ------------------------------------------------------------------- players & analytics

PlayerId = Path(ge=1, le=2**31 - 1)
LeaderLimit = Query(20, ge=1, le=100)


def stats_filters(
    match_type: str | None = Query(None, max_length=10, examples=["T20"]),
    gender: str | None = Query(None, max_length=20),
    season: str | None = Query(None, max_length=20),
    team_id: int | None = Query(None, ge=1, description="only innings played for this team"),
    venue_id: int | None = Query(None, ge=1, description="only matches at this venue"),
) -> StatsFilters:
    return StatsFilters(
        match_type=match_type, gender=gender, season=season, team_id=team_id, venue_id=venue_id
    )


@router.get("/players", response_model=list[PlayerSearchResult])
def search_players(
    q: str = Query(min_length=2, max_length=60, description="name contains"),
    limit: int = Query(20, ge=1, le=50),
    db: Session = Depends(get_db),
) -> list[PlayerSearchResult]:
    return analytics.search_players(db, q, limit)


@router.get("/players/{player_id}", response_model=PlayerProfile)
def get_player(
    player_id: int = PlayerId,
    f: StatsFilters = Depends(stats_filters),
    db: Session = Depends(get_db),
) -> PlayerProfile:
    """Career batting and bowling, one row per format. Filters narrow the career."""
    return analytics.player_profile(db, player_id, f)


@router.get("/players/{player_id}/innings", response_model=PlayerInnings)
def get_player_innings(
    player_id: int = PlayerId,
    limit: int = Query(20, ge=1, le=200),
    f: StatsFilters = Depends(stats_filters),
    db: Session = Depends(get_db),
) -> PlayerInnings:
    """Most recent batting and bowling innings (for form charts)."""
    return analytics.player_innings(db, player_id, f, limit)


@router.get("/leaders/batting", response_model=list[BattingLeader])
def batting_leaders(
    sort: Literal["runs", "average", "strike_rate", "sixes", "hundreds"] = "runs",
    min_innings: int = Query(1, ge=1, le=500, description="qualification"),
    limit: int = LeaderLimit,
    f: StatsFilters = Depends(stats_filters),
    db: Session = Depends(get_db),
) -> list[BattingLeader]:
    return analytics.batting_leaders(db, f, sort, min_innings, limit)


@router.get("/leaders/bowling", response_model=list[BowlingLeader])
def bowling_leaders(
    sort: Literal["wickets", "average", "economy", "strike_rate", "five_wickets"] = "wickets",
    min_innings: int = Query(1, ge=1, le=500, description="qualification"),
    limit: int = LeaderLimit,
    f: StatsFilters = Depends(stats_filters),
    db: Session = Depends(get_db),
) -> list[BowlingLeader]:
    return analytics.bowling_leaders(db, f, sort, min_innings, limit)


@router.get("/teams/{team_id}/head-to-head", response_model=HeadToHead)
def head_to_head(
    team_id: int = Path(ge=1, le=2**31 - 1),
    opponent_id: int = Query(ge=1, le=2**31 - 1),
    match_type: str | None = Query(None, max_length=10),
    db: Session = Depends(get_db),
) -> HeadToHead:
    if team_id == opponent_id:
        raise AppError("A team cannot play itself; pick a different opponent")
    return analytics.head_to_head(db, team_id, opponent_id, match_type)


@router.get("/matches/{match_id}/progression", response_model=MatchProgression)
def get_progression(match_id: int = MatchId, db: Session = Depends(get_db)) -> MatchProgression:
    """Runs and wickets per over for each innings (worm and Manhattan charts)."""
    return analytics.match_progression(db, match_id)


@router.get("/teams/{team_id}", response_model=TeamProfile)
def get_team(
    team_id: int = Path(ge=1, le=2**31 - 1),
    match_type: str | None = Query(None, max_length=10),
    db: Session = Depends(get_db),
) -> TeamProfile:
    """Results per format, most frequent opponents and the team's top players."""
    return analytics.team_profile(db, team_id, match_type)


@router.get("/venues", response_model=list[VenueListItem])
def list_venues(
    q: str | None = Query(None, min_length=2, max_length=60, description="name or city contains"),
    limit: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
) -> list[VenueListItem]:
    """Venues with imported matches, busiest first."""
    return analytics.list_venues(db, q, limit)


@router.get("/venues/{venue_id}", response_model=VenueProfile)
def get_venue(
    venue_id: int = Path(ge=1, le=2**31 - 1),
    match_type: str | None = Query(None, max_length=10),
    db: Session = Depends(get_db),
) -> VenueProfile:
    """Scoring and results at a ground: first-innings average, batting first vs second."""
    return analytics.venue_profile(db, venue_id, match_type)
