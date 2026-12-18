"""Reads Highlightly's cricket matches. Shown as they are: never mixed into the statistics."""

import logging
import re
from datetime import datetime, timedelta
from typing import Any

from pydantic import BaseModel, ValidationError
from sqlalchemy.orm import Session

from app.live.client import LiveClient
from app.live.schemas import SOURCE, LiveBoard, LiveDay, LivePhase
from app.live.service import Feed, RawMatch, get_board, parse_time

logger = logging.getLogger("matchiq.live")

FINAL = {"Finished", "Cancelled", "Abandoned", "Postponed"}
IN_PROGRESS = {
    "In play",
    "Stumps",
    "Lunch",
    "Tea",
    "Drinks",
    "Timeout",
    "Innings break",
}
# The provider files all first-class cricket under TEST and all one-day cricket under ODI,
# so "Test" or "ODI" would wrongly call a domestic match an international.
FORMATS = {"TEST": "Multi-day", "ODI": "One-day", "T20": "T20"}

FEED = Feed(
    sport="cricket",
    base_url="https://cricket.highlightly.net",
    starts_at=lambda m: parse_time(m.get("startTime")),
    is_final=lambda m: (m.get("state") or {}).get("description") in FINAL,
    longest=timedelta(days=6),
)


class LiveCricketSide(BaseModel):
    name: str
    score: str | None  # "224/7", "147 & 261"
    overs: str | None  # "16/50": 16 of 50 overs bowled
    target: int | None


class LiveCricketMatch(BaseModel):
    id: str
    competition: str
    format: str | None
    starts_at: datetime | None
    venue: str | None
    phase: LivePhase
    status: str  # the provider's wording: "In play", "Stumps"...
    report: str | None
    home: LiveCricketSide
    away: LiveCricketSide


class LiveCricketBoard(LiveBoard):
    matches: list[LiveCricketMatch]


def _side(match: RawMatch, which: str) -> LiveCricketSide:
    state = match["state"]["teams"][which] or {}
    info = state.get("info") or ""
    overs = re.search(r"([\d.]+(?:/\d+)?) ov", info)
    target = re.search(r"T:(\d+)", info)
    return LiveCricketSide(
        name=match[f"{which}Team"]["name"],
        score=state.get("score"),
        overs=overs.group(1) if overs else None,
        target=int(target.group(1)) if target else None,
    )


def _phase(status: str) -> LivePhase:
    if status == "Finished":
        return LivePhase.FINISHED
    if status == "Scheduled":
        return LivePhase.UPCOMING
    return LivePhase.LIVE if status in IN_PROGRESS else LivePhase.OTHER


def parse_match(match: RawMatch) -> LiveCricketMatch:
    status = match["state"]["description"]
    fmt: Any = match.get("format")
    return LiveCricketMatch(
        id=str(match["id"]),
        competition=match["league"]["name"],
        format=FORMATS.get(fmt, fmt),
        starts_at=parse_time(match.get("startTime")),
        venue=(match.get("venue") or {}).get("name"),
        phase=_phase(status),
        status=status,
        report=match["state"].get("report"),
        home=_side(match, "home"),
        away=_side(match, "away"),
    )


def live_board(db: Session, client: LiveClient | None, day: LiveDay) -> LiveCricketBoard:
    board = get_board(db, client, FEED, day)
    matches = []
    for raw in board.matches:
        try:
            matches.append(parse_match(raw))
        except (KeyError, TypeError, AttributeError, ValidationError):
            logger.warning("Skipped an unreadable live cricket match: %s", raw.get("id"))
    return LiveCricketBoard(
        day=day,
        date=board.date,
        updated_at=board.updated_at,
        notice=board.notice,
        source=SOURCE,
        matches=matches,
    )
