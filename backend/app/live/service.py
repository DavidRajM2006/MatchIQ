"""Decides when to ask the provider again and when to serve what is saved.

The free plan allows 100 requests per sport per day and returns 100 matches per request, so:
- nothing is fetched unless somebody opens a live page, and visitors share saved results;
- only pages holding a match that may have changed since they were saved are fetched again;
- the fewer requests are left for the day, the longer the gap between updates.
"""

import logging
import threading
from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from typing import Any

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.live.client import PAGE_SIZE, LiveClient, ProviderError
from app.live.models import LivePage, LiveQuota
from app.live.schemas import LiveDay

logger = logging.getLogger("matchiq.live")

DEFAULT_DAILY_LIMIT = 100  # until the provider tells us
MIN_GAP = timedelta(minutes=2)
# 1 would spread requests evenly over 24 hours even if nobody is watching. Higher values
# update faster while someone is; the gap then grows as the allowance shrinks.
BURST = 2
# Kept back from routine updates, so opening another day still works late in the day.
RESERVE = 6
PAUSED = timedelta(days=30)  # no routine updates until the allowance renews
MAX_PAGES = 10
KEEP_DAYS = 3
RETRY_AFTER_ERROR = timedelta(minutes=5)
RETRY_WHEN_USED_UP = timedelta(hours=1)

RawMatch = dict[str, Any]


@dataclass(frozen=True)
class Feed:
    """How to read one sport's matches."""

    sport: str
    base_url: str
    starts_at: Callable[[RawMatch], datetime | None]
    is_final: Callable[[RawMatch], bool]
    longest: timedelta  # no match is still changing this long after its start


@dataclass(frozen=True)
class Board:
    date: date
    matches: list[RawMatch]
    updated_at: datetime
    notice: str | None


class LiveUnavailable(AppError):
    status_code = 503


_locks: defaultdict[str, threading.Lock] = defaultdict(threading.Lock)


def utc_now() -> datetime:
    return datetime.now(UTC)


def _utc(value: datetime) -> datetime:
    """SQLite (tests) drops the time zone; every stored time is UTC."""
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


def parse_time(value: object) -> datetime | None:
    try:
        return _utc(datetime.fromisoformat(value)) if isinstance(value, str) else None
    except ValueError:
        return None


def _may_have_changed(feed: Feed, page: LivePage, now: datetime) -> bool:
    """Has any match on the page been able to change since the page was saved?"""
    for match in page.matches:
        start = feed.starts_at(match)
        if start is None or start > now or feed.is_final(match):
            continue
        if _utc(page.fetched_at) < start + feed.longest:
            return True
    return False


def _remaining(quota: LiveQuota | None, now: datetime) -> int:
    """Requests left today. The allowance is assumed to renew at midnight UTC."""
    if quota is None:
        return DEFAULT_DAILY_LIMIT
    if _utc(quota.updated_at).date() < now.date():
        return quota.daily_limit
    return quota.remaining


def update_gap(remaining: int, pages: int, now: datetime) -> timedelta:
    """How old scores may get before they are fetched again."""
    midnight = datetime.combine(now.date() + timedelta(days=1), datetime.min.time(), UTC)
    if remaining - pages < RESERVE:
        return PAUSED
    return max(MIN_GAP, (midnight - now) * pages / (remaining - RESERVE + 1) / BURST)


class _Refresher:
    def __init__(self, db: Session, client: LiveClient, feed: Feed, day: date, now: datetime):
        self.db, self.client, self.feed, self.day, self.now = db, client, feed, day, now
        self.pages: dict[int, LivePage] = {}
        self.quota: LiveQuota | None = None

    def load(self) -> None:
        # populate_existing: another request may have saved newer rows while we waited.
        rows = self.db.scalars(
            select(LivePage)
            .where(LivePage.sport == self.feed.sport, LivePage.day == self.day)
            .execution_options(populate_existing=True)
        )
        self.pages = {p.page_offset: p for p in rows}
        self.quota = self.db.get(LiveQuota, self.feed.sport, populate_existing=True)

    def active(self) -> list[LivePage]:
        return [p for p in self.pages.values() if _may_have_changed(self.feed, p, self.now)]

    def missing(self) -> list[int]:
        if not self.pages:
            return [0]
        total = max(self.pages.values(), key=lambda p: _utc(p.fetched_at)).total
        wanted = range(0, min(total, MAX_PAGES * PAGE_SIZE), PAGE_SIZE)
        return [offset for offset in wanted if offset not in self.pages]

    def due(self) -> list[int]:
        missing = self.missing()
        active = self.active()
        if active:
            gap = update_gap(_remaining(self.quota, self.now), len(active), self.now)
            if min(_utc(p.fetched_at) for p in active) + gap <= self.now:
                return sorted({*missing, *(p.page_offset for p in active)})
        return missing

    def blocked(self) -> bool:
        return (
            self.quota is not None
            and self.quota.retry_at is not None
            and _utc(self.quota.retry_at) > self.now
        )

    def refresh(self) -> None:
        """Fetch what is due. Each page is committed, so a failure keeps earlier ones."""
        queue = self.due()
        known_total = next(iter(self.pages.values())).total if self.pages else None
        done: set[int] = set()
        while queue:
            offset = queue.pop(0)
            try:
                total = self._fetch(offset)
            except ProviderError as exc:
                self._record_failure(exc)
                return
            done.add(offset)
            if known_total is not None and total != known_total:
                # Matches were added or removed, so every page's contents have moved.
                for stale in [o for o in self.pages if o >= max(total, 1)]:
                    self.db.delete(self.pages.pop(stale))
                self.db.commit()
                queue = [o for o in sorted(self.pages) if o not in done]
            known_total = total
            queue += [o for o in self.missing() if o not in queue and o not in done]

    def _quota_row(self) -> LiveQuota:
        if self.quota is None:
            self.quota = LiveQuota(
                sport=self.feed.sport,
                daily_limit=DEFAULT_DAILY_LIMIT,
                remaining=DEFAULT_DAILY_LIMIT,
                updated_at=self.now,
            )
            self.db.add(self.quota)
        return self.quota

    def _fetch(self, offset: int) -> int:
        result = self.client.matches(self.feed.base_url, self.day, offset)
        page = self.pages.get(offset)
        if page is None:
            page = LivePage(sport=self.feed.sport, day=self.day, page_offset=offset)
            self.db.add(page)
            self.pages[offset] = page
        page.fetched_at, page.total, page.matches = self.now, result.total, result.matches

        left = _remaining(self.quota, self.now)
        quota = self._quota_row()
        quota.daily_limit = result.daily_limit or quota.daily_limit
        quota.remaining = result.remaining if result.remaining is not None else max(left - 1, 0)
        quota.updated_at, quota.retry_at, quota.problem = self.now, None, None
        self.db.commit()
        return result.total

    def _record_failure(self, exc: ProviderError) -> None:
        left = _remaining(self.quota, self.now)
        quota = self._quota_row()
        quota.remaining = 0 if exc.out_of_requests else left
        quota.updated_at = self.now
        quota.retry_at = self.now + (
            RETRY_WHEN_USED_UP if exc.out_of_requests else RETRY_AFTER_ERROR
        )
        quota.problem = str(exc)
        self.db.commit()

    def forget_old_days(self) -> None:
        cutoff = self.now.date() - timedelta(days=KEEP_DAYS)
        self.db.execute(
            delete(LivePage).where(LivePage.sport == self.feed.sport, LivePage.day < cutoff)
        )
        self.db.commit()


def day_to_date(day: LiveDay, now: datetime) -> date:
    shift = {LiveDay.YESTERDAY: -1, LiveDay.TODAY: 0, LiveDay.TOMORROW: 1}[day]
    return now.date() + timedelta(days=shift)


def get_board(
    db: Session, client: LiveClient | None, feed: Feed, day: LiveDay, now: datetime | None = None
) -> Board:
    """The day's matches, updated from the provider first if that is due and allowed."""
    if client is None:
        raise LiveUnavailable("Live scores are not set up on this server.")
    now = now or utc_now()
    r = _Refresher(db, client, feed, day_to_date(day, now), now)
    r.load()
    if r.due() and not r.blocked():
        # One request at a time per sport: the others wait, then find the new scores saved.
        with _locks[feed.sport]:
            r.load()
            if r.due() and not r.blocked():
                r.refresh()
                r.forget_old_days()
                r.load()

    problem = r.quota.problem if r.quota is not None and r.blocked() else None
    if not r.pages:
        raise LiveUnavailable(problem or "Live scores are not available right now.")

    matches: dict[str, RawMatch] = {}
    for offset in sorted(r.pages):
        for match in r.pages[offset].matches:
            matches.setdefault(str(match.get("id")), match)
    times = [_utc(p.fetched_at) for p in r.active()]
    updated_at = min(times) if times else max(_utc(p.fetched_at) for p in r.pages.values())
    if problem is None and times and _remaining(r.quota, now) - len(times) < RESERVE:
        problem = "Today's live score allowance is nearly used up, so updates are paused."
    incomplete = "Some of this day's matches could not be loaded." if r.missing() else None
    return Board(r.day, list(matches.values()), updated_at, problem or incomplete)
