"""Reads Highlightly's football matches. Shown as they are: never mixed into the statistics."""

import logging
import re
from datetime import datetime, timedelta

from pydantic import BaseModel, ValidationError
from sqlalchemy.orm import Session

from app.live.client import LiveClient
from app.live.schemas import SOURCE, LiveBoard, LiveDay, LivePhase
from app.live.service import Feed, RawMatch, get_board, parse_time

logger = logging.getLogger("matchiq.live")

FINISHED = {"Finished", "Finished after penalties", "Finished after extra time", "Awarded"}
FINAL = FINISHED | {"Postponed", "Cancelled", "Abandoned"}
IN_PROGRESS = {
    "First half",
    "Half time",
    "Second half",
    "Extra time",
    "Break time",
    "Penalties",
    "In progress",
}

FEED = Feed(
    sport="football",
    base_url="https://soccer.highlightly.net",
    starts_at=lambda m: parse_time(m.get("date")),
    is_final=lambda m: (m.get("state") or {}).get("description") in FINAL,
    longest=timedelta(hours=5),
)


class LiveFootballSide(BaseModel):
    name: str
    goals: int | None
    penalties: int | None


class LiveFootballMatch(BaseModel):
    id: str
    country: str | None
    competition: str
    round: str | None
    starts_at: datetime | None
    phase: LivePhase
    status: str  # the provider's wording: "First half", "Postponed"...
    minute: int | None  # only while the match is in progress
    home: LiveFootballSide
    away: LiveFootballSide


class LiveFootballBoard(LiveBoard):
    matches: list[LiveFootballMatch]


def _pair(score: str | None) -> tuple[int | None, int | None]:
    """ "2 - 1" -> (2, 1), home side first."""
    found = re.fullmatch(r"\s*(\d+)\s*-\s*(\d+)\s*", score or "")
    return (int(found.group(1)), int(found.group(2))) if found else (None, None)


def _phase(status: str) -> LivePhase:
    if status in FINISHED:
        return LivePhase.FINISHED
    if status in ("Not started", "To be announced"):
        return LivePhase.UPCOMING
    return LivePhase.LIVE if status in IN_PROGRESS else LivePhase.OTHER


def parse_match(match: RawMatch) -> LiveFootballMatch:
    state = match["state"]
    phase = _phase(state["description"])
    goals = _pair(state["score"].get("current"))
    penalties = _pair(state["score"].get("penalties"))
    return LiveFootballMatch(
        id=str(match["id"]),
        country=(match.get("country") or {}).get("name"),
        competition=match["league"]["name"],
        round=match.get("round"),
        starts_at=parse_time(match.get("date")),
        phase=phase,
        status=state["description"],
        minute=state.get("clock") if phase == LivePhase.LIVE else None,
        home=LiveFootballSide(
            name=match["homeTeam"]["name"], goals=goals[0], penalties=penalties[0]
        ),
        away=LiveFootballSide(
            name=match["awayTeam"]["name"], goals=goals[1], penalties=penalties[1]
        ),
    )


def live_board(db: Session, client: LiveClient | None, day: LiveDay) -> LiveFootballBoard:
    board = get_board(db, client, FEED, day)
    matches = []
    for raw in board.matches:
        try:
            matches.append(parse_match(raw))
        except (KeyError, TypeError, AttributeError, ValidationError):
            logger.warning("Skipped an unreadable live football match: %s", raw.get("id"))
    return LiveFootballBoard(
        day=day,
        date=board.date,
        updated_at=board.updated_at,
        notice=board.notice,
        source=SOURCE,
        matches=matches,
    )
