"""API response shapes (Pydantic). Kept separate from ORM models so the database
layout can change without silently changing the public API."""

from pydantic import BaseModel, ConfigDict

from app.shared.models import DataKind


class DataSourceRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    slug: str
    name: str
    kind: DataKind
    url: str | None
    licence: str
    attribution: str


# References used by both sports' API responses.


class SourceRef(BaseModel):
    """Provenance attached to every response with imported data (always show the source)."""

    slug: str
    name: str
    kind: DataKind
    attribution: str


class TeamRef(BaseModel):
    id: int
    name: str


class TeamRead(TeamRef):
    gender: str


class PlayerRef(BaseModel):
    id: int
    name: str


class VenueRef(BaseModel):
    id: int
    name: str
    city: str | None
