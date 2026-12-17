from typing import Any

from fastapi import APIRouter, Depends, Path, Query
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.pagination import Page, PageParams, page_params
from app.football import analytics, service
from app.football.schemas import (
    CompetitionRead,
    FootballLeader,
    FootballMatchDetail,
    FootballMatchSummary,
    FootballPlayerProfile,
    FootballPlayerSearchResult,
    FootballTeamProfile,
    MatchShots,
    SeasonOverview,
    ShotEntry,
)
from app.shared.schemas import TeamRead

router = APIRouter(prefix="/football", tags=["football"])

MatchId = Path(ge=1, le=2**31 - 1)


def _id() -> Any:
    """A fresh id parameter per route: FastAPI binds a shared Path() to the first name it sees."""
    return Path(ge=1, le=2**31 - 1)


def player_filters(
    competition_id: int | None = Query(None, ge=1),
    season_id: int | None = Query(None, ge=1),
    team_id: int | None = Query(None, ge=1),
    gender: str | None = Query(None, pattern="^(male|female)$"),
) -> analytics.PlayerFilters:
    return analytics.PlayerFilters(
        competition_id=competition_id, season_id=season_id, team_id=team_id, gender=gender
    )


@router.get("/competitions", response_model=list[CompetitionRead])
def list_competitions(db: Session = Depends(get_db)) -> list[CompetitionRead]:
    """Imported competitions and their seasons (with match counts)."""
    return service.list_competitions(db)


@router.get("/teams", response_model=list[TeamRead])
def list_teams(
    gender: str | None = Query(None, pattern="^(male|female)$"),
    q: str | None = Query(None, min_length=2, max_length=50),
    db: Session = Depends(get_db),
) -> list[TeamRead]:
    return [
        TeamRead(id=t.id, name=t.name, gender=t.gender) for t in service.list_teams(db, gender, q)
    ]


@router.get("/matches", response_model=Page[FootballMatchSummary])
def list_matches(
    competition_id: int | None = Query(None, ge=1),
    season_id: int | None = Query(None, ge=1),
    team_id: int | None = Query(None, ge=1),
    gender: str | None = Query(None, pattern="^(male|female)$"),
    page: PageParams = Depends(page_params),
    db: Session = Depends(get_db),
) -> Page[FootballMatchSummary]:
    """Matches, newest first."""
    f = service.MatchFilters(
        competition_id=competition_id, season_id=season_id, team_id=team_id, gender=gender
    )
    items, total = service.list_matches(db, f, page.limit, page.offset)
    return Page(items=items, total=total, limit=page.limit, offset=page.offset)


@router.get("/matches/{match_id}", response_model=FootballMatchDetail)
def get_match(match_id: int = MatchId, db: Session = Depends(get_db)) -> FootballMatchDetail:
    """Result, team statistics, goals and lineups."""
    return service.match_detail(db, match_id)


@router.get("/matches/{match_id}/shots", response_model=MatchShots)
def get_shots(match_id: int = MatchId, db: Session = Depends(get_db)) -> MatchShots:
    """Every shot with its location and xG (for shot maps and xG timelines)."""
    return service.match_shots(db, match_id)


@router.get("/players", response_model=list[FootballPlayerSearchResult])
def search_players(
    q: str = Query(min_length=2, max_length=60),
    limit: int = Query(10, ge=1, le=50),
    db: Session = Depends(get_db),
) -> list[FootballPlayerSearchResult]:
    """Search by known name ("Messi") or full name, most appearances first."""
    return analytics.search_players(db, q, limit)


@router.get("/players/{player_id}", response_model=FootballPlayerProfile)
def get_player(
    player_id: int = _id(),
    f: analytics.PlayerFilters = Depends(player_filters),
    db: Session = Depends(get_db),
) -> FootballPlayerProfile:
    """Totals, per-90 rates, a row per competition season, and recent matches."""
    return analytics.player_profile(db, player_id, f)


@router.get("/players/{player_id}/shots", response_model=list[ShotEntry])
def get_player_shots(
    player_id: int = _id(),
    f: analytics.PlayerFilters = Depends(player_filters),
    db: Session = Depends(get_db),
) -> list[ShotEntry]:
    """Every shot the player took (penalty shoot-outs excluded), for a shot map."""
    return service.player_shots(db, player_id, f.season_id, f.competition_id)


@router.get("/leaders", response_model=list[FootballLeader])
def get_leaders(
    sort: str = Query("goals", pattern="^[a-z_0-9]+$", max_length=30),
    min_minutes: int | None = Query(None, ge=0, le=100_000),
    limit: int = Query(20, ge=1, le=100),
    f: analytics.PlayerFilters = Depends(player_filters),
    db: Session = Depends(get_db),
) -> list[FootballLeader]:
    """Player leaderboards. Per-90 sorts default to a 270-minute minimum."""
    return analytics.leaders(db, f, sort, min_minutes, limit)


@router.get("/teams/{team_id}", response_model=FootballTeamProfile)
def get_team(
    team_id: int = _id(),
    season_id: int | None = Query(None, ge=1),
    db: Session = Depends(get_db),
) -> FootballTeamProfile:
    """Record per competition season (with xG for and against), matches and top players."""
    return analytics.team_profile(db, team_id, season_id)


@router.get("/seasons/{season_id}", response_model=SeasonOverview)
def get_season(season_id: int = _id(), db: Session = Depends(get_db)) -> SeasonOverview:
    """A tournament: group tables, knockout rounds and leading players."""
    return analytics.season_overview(db, season_id)
