from datetime import date

from fastapi import APIRouter, Depends, Path, Query
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.pagination import Page, PageParams, page_params
from app.cricket import repository as repo
from app.cricket import service
from app.cricket.schemas import MatchDetail, MatchSummary, Scorecard, TeamRead

router = APIRouter(prefix="/cricket", tags=["cricket"])

MatchId = Path(ge=1, le=2**31 - 1)


@router.get("/matches", response_model=Page[MatchSummary])
def list_matches(
    match_type: str | None = Query(None, max_length=10, examples=["T20"]),
    gender: str | None = Query(None, max_length=20, examples=["female"]),
    team_id: int | None = Query(None, ge=1),
    season: str | None = Query(None, max_length=20, examples=["2024/25"]),
    date_from: date | None = None,
    date_to: date | None = None,
    page: PageParams = Depends(page_params),
    db: Session = Depends(get_db),
) -> Page[MatchSummary]:
    """Matches, newest first. All filters are optional and combine with AND."""
    filters = repo.MatchFilters(match_type, gender, team_id, season, date_from, date_to)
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
