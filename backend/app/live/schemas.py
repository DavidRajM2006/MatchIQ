from datetime import date, datetime
from enum import StrEnum

from pydantic import BaseModel

from app.shared.models import DataKind
from app.shared.schemas import SourceRef

SOURCE = SourceRef(
    slug="highlightly",
    name="Highlightly",
    kind=DataKind.LIVE,
    attribution="Live scores from Highlightly (highlightly.net). "
    "Scores can be delayed or corrected.",
)


class LiveDay(StrEnum):
    YESTERDAY = "yesterday"
    TODAY = "today"
    TOMORROW = "tomorrow"


class LivePhase(StrEnum):
    LIVE = "live"  # started and not over, including breaks
    UPCOMING = "upcoming"
    FINISHED = "finished"
    OTHER = "other"  # postponed, cancelled, no live coverage...


class LiveBoard(BaseModel):
    """What both sports' live pages share; each sport adds its own `matches`."""

    day: LiveDay
    date: date  # the UTC day the list covers
    updated_at: datetime  # age of the oldest score on the page that may still change
    notice: str | None  # why scores may be older than usual, if they are
    source: SourceRef
