from fastapi import APIRouter, Depends, Path, Query
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.pagination import Page, PageParams, page_params
from app.football import service
from app.football.schemas import (
    CompetitionRead,
    FootballMatchDetail,
    FootballMatchSummary,
    MatchShots,
)
from app.shared.schemas import TeamRead

router = APIRouter(prefix="/football", tags=["football"])

MatchId = Path(ge=1, le=2**31 - 1)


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
