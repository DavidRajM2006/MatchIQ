"""Entities shared by both sports.

`DataSource` is the provenance anchor: every imported fact row (matches, deliveries,
events...) will carry a foreign key to it, so the UI can always say where a number
came from and whether it is sample, historical or live data.
"""

import enum
from datetime import datetime

from sqlalchemy import DateTime, Enum, ForeignKey, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


class DataKind(enum.StrEnum):
    SAMPLE = "sample"  # synthetic demo data, never real-world statistics
    HISTORICAL = "historical"  # real, completed matches from an attributed dataset
    LIVE = "live"  # fetched from a live API, may change


class DataSource(Base):
    __tablename__ = "data_source"

    id: Mapped[int] = mapped_column(primary_key=True)
    slug: Mapped[str] = mapped_column(String(50), unique=True)
    name: Mapped[str] = mapped_column(String(200))
    kind: Mapped[DataKind] = mapped_column(
        Enum(
            DataKind,
            name="kind",
            native_enum=False,
            create_constraint=True,
            length=20,
            values_callable=lambda e: [m.value for m in e],
        )
    )
    url: Mapped[str | None] = mapped_column(String(500))
    licence: Mapped[str] = mapped_column(String(200))
    attribution: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Person(Base):
    """A player or official. Identity comes from the source's own stable id, never the name,
    because names are not unique (and the same person may be spelled differently)."""

    __tablename__ = "person"
    __table_args__ = (UniqueConstraint("data_source_id", "external_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    data_source_id: Mapped[int] = mapped_column(ForeignKey("data_source.id"))
    external_id: Mapped[str] = mapped_column(String(50))
    name: Mapped[str] = mapped_column(String(200), index=True)


class Team(Base):
    """A team, scoped by sport and gender ("India" men's cricket != "India" women's cricket)."""

    __tablename__ = "team"
    __table_args__ = (UniqueConstraint("sport", "name", "gender"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    sport: Mapped[str] = mapped_column(String(20))  # "cricket" | "football"
    name: Mapped[str] = mapped_column(String(200))
    gender: Mapped[str] = mapped_column(String(20))


class Venue(Base):
    __tablename__ = "venue"
    __table_args__ = (UniqueConstraint("data_source_id", "external_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    data_source_id: Mapped[int] = mapped_column(ForeignKey("data_source.id"))
    external_id: Mapped[str] = mapped_column(String(50))
    name: Mapped[str] = mapped_column(String(300))
    city: Mapped[str | None] = mapped_column(String(200))
