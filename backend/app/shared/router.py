from fastapi import APIRouter, Depends, Path
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.errors import NotFoundError
from app.shared import repository
from app.shared.models import DataKind
from app.shared.schemas import DataSourceRead

router = APIRouter(prefix="/sources", tags=["data sources"])


@router.get("", response_model=list[DataSourceRead])
def list_sources(
    kind: DataKind | None = None, db: Session = Depends(get_db)
) -> list[DataSourceRead]:
    """All datasets MatchIQ uses, with licence and attribution. Filter with ?kind=."""
    return [DataSourceRead.model_validate(s) for s in repository.list_sources(db, kind)]


@router.get("/{slug}", response_model=DataSourceRead)
def get_source(
    slug: str = Path(pattern=r"^[a-z0-9-]{1,50}$"),
    db: Session = Depends(get_db),
) -> DataSourceRead:
    source = repository.get_source_by_slug(db, slug)
    if source is None:
        raise NotFoundError(f"Data source '{slug}' not found")
    return DataSourceRead.model_validate(source)
