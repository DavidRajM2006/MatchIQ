from typing import Any

from fastapi import APIRouter, Depends, Path, Query
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.db import get_db
from app.core.errors import AppError
from app.core.pagination import Page, PageParams, page_params
from app.football import analytics, service
from app.football.live import LiveFootballBoard, live_board
from app.football.schemas import (
    CompetitionRead,
    EventPage,
    FootballLeader,
    FootballMatchDetail,
    FootballMatchSummary,
    FootballPlayerProfile,
    FootballPlayerSearchResult,
    FootballTeamProfile,
    Frame360Read,
    MatchShots,
    SeasonOverview,
    ShotEntry,
)
from app.live.client import LiveClient, get_live_client
from app.live.schemas import LiveDay
from app.shared.schemas import TeamRead

router = APIRouter(prefix="/football", tags=["football"])

MatchId = Path(ge=1, le=2**31 - 1)


def _id() -> Any:
    """A fresh id parameter per route: FastAPI binds a shared Path() to the first name it sees."""
    return Path(ge=1, le=2**31 - 1)


class EventExplorerDisabled(AppError):
    status_code = 403


def event_explorer_enabled(settings: Settings = Depends(get_settings)) -> None:
    """The raw-event endpoints can be switched off (FOOTBALL_EVENT_EXPLORER=false)."""
    if not settings.football_event_explorer:
        raise EventExplorerDisabled("The football event explorer is turned off on this server.")


def player_filters(
    competition_id: int | None = Query(None, ge=1),
    season_id: int | None = Query(None, ge=1),
    team_id: int | None = Query(None, ge=1),
    gender: str | None = Query(None, pattern="^(male|female)$"),
) -> analytics.PlayerFilters:
    return analytics.PlayerFilters(
        competition_id=competition_id, season_id=season_id, team_id=team_id, gender=gender
    )


@router.get("/live", response_model=LiveFootballBoard, responses={503: {}})
def live_matches(
    day: LiveDay = LiveDay.TODAY,
    db: Session = Depends(get_db),
    client: LiveClient | None = Depends(get_live_client),
) -> LiveFootballBoard:
    """Scores for one UTC day from a live provider, saved and shared between visitors.

    Kept apart from MatchIQ's statistics. 503 if live scores are not set up or unavailable.
    """
    return live_board(db, client, day)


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
def get_match(
    match_id: int = MatchId,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> FootballMatchDetail:
    """Result, managers, formations, team statistics, timeline and lineups."""
    detail = service.match_detail(db, match_id)
    detail.event_explorer = settings.football_event_explorer
    return detail


@router.get("/matches/{match_id}/shots", response_model=MatchShots)
def get_shots(
    match_id: int = MatchId,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> MatchShots:
    """Shots with location and xG; with the event explorer on, each shot's freeze frame."""
    shots = service.match_shots(db, match_id)
    if not settings.football_event_explorer:
        for shot in shots.shots:
            shot.freeze_frame = None
    return shots


@router.get(
    "/matches/{match_id}/events",
    response_model=EventPage,
    dependencies=[Depends(event_explorer_enabled)],
)
def get_events(
    match_id: int = MatchId,
    type: list[str] = Query([], description="event types, e.g. Pass, Shot, Pressure"),  # noqa: A002
    team_id: int | None = Query(None, ge=1),
    player_id: int | None = Query(None, ge=1),
    period: int | None = Query(None, ge=1, le=5),
    limit: int = Query(100, ge=1, le=service.EVENT_PAGE_MAX),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
) -> EventPage:
    """Every event with all of its StatsBomb fields (`details`), in match order."""
    return service.match_events(
        db,
        match_id,
        types=type,
        team_id=team_id,
        player_id=player_id,
        period=period,
        limit=limit,
        offset=offset,
    )


@router.get(
    "/matches/{match_id}/events/{idx}/360",
    response_model=Frame360Read,
    dependencies=[Depends(event_explorer_enabled)],
)
def get_event_frame(
    match_id: int = MatchId, idx: int = _id(), db: Session = Depends(get_db)
) -> Frame360Read:
    """StatsBomb 360: where the visible players stood at this event."""
    return service.event_frame(db, match_id, idx)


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
