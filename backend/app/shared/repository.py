"""Database queries for shared entities. Routers never build SQL themselves."""

from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.shared.models import DataKind, DataSource


def list_sources(db: Session, kind: DataKind | None = None) -> Sequence[DataSource]:
    stmt = select(DataSource).order_by(DataSource.name)
    if kind is not None:
        stmt = stmt.where(DataSource.kind == kind)
    return db.scalars(stmt).all()


def get_source_by_slug(db: Session, slug: str) -> DataSource | None:
    return db.scalars(select(DataSource).where(DataSource.slug == slug)).one_or_none()
