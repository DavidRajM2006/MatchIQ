"""Saved provider responses, so restarts and extra visitors don't use up the daily allowance.

Live data stays in these two tables, apart from the historical statistics.
"""

from datetime import date, datetime
from typing import Any

from sqlalchemy import JSON, Date, DateTime, Integer, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


class LivePage(Base):
    """One page (up to 100 matches) of a sport's match list for one UTC day."""

    __tablename__ = "live_page"

    sport: Mapped[str] = mapped_column(String(20), primary_key=True)
    day: Mapped[date] = mapped_column(Date, primary_key=True)
    page_offset: Mapped[int] = mapped_column(Integer, primary_key=True)
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    total: Mapped[int] = mapped_column(Integer)
    matches: Mapped[list[dict[str, Any]]] = mapped_column(JSON().with_variant(JSONB, "postgresql"))


class LiveQuota(Base):
    """What the provider last said about a sport's daily request allowance."""

    __tablename__ = "live_quota"

    sport: Mapped[str] = mapped_column(String(20), primary_key=True)
    daily_limit: Mapped[int] = mapped_column(Integer)
    remaining: Mapped[int] = mapped_column(Integer)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    # After a failure, don't ask again before this time.
    retry_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    problem: Mapped[str | None] = mapped_column(String(200))
