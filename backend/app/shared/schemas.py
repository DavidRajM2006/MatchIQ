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
