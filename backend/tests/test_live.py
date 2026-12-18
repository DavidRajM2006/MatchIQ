"""Live scores. Every match here is invented; nothing calls the real provider."""

from collections.abc import Iterator
from datetime import UTC, date, datetime, timedelta
from typing import Any

import httpx2 as httpx
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.cricket import live as cricket_live
from app.football import live as football_live
from app.live import service
from app.live.client import HighlightlyClient, ProviderError, ProviderPage, get_live_client
from app.live.schemas import LiveDay, LivePhase
from app.live.service import Board, LiveUnavailable, get_board, update_gap
from app.main import create_app

NOON = datetime(2030, 6, 1, 12, tzinfo=UTC)


def football(id: int, start: datetime, status: str, score: str | None = None) -> dict[str, Any]:
    return {
        "id": id,
        "round": "Round 1",
        "date": start.isoformat().replace("+00:00", ".000Z"),
        "country": {"name": "Inventia"},
        "state": {
            "clock": 50 if score else None,
            "score": {"current": score, "penalties": None},
            "description": status,
        },
        "homeTeam": {"name": f"Home {id}"},
        "awayTeam": {"name": f"Away {id}"},
        "league": {"name": "Invented League"},
    }


def cricket(status: str, home: dict[str, Any], away: dict[str, Any], fmt: str) -> dict[str, Any]:
    return {
        "id": "7",
        "format": fmt,
        "startTime": "2030-06-01T09:00:00.000Z",
        "venue": {"name": "Invented Oval"},
        "state": {
            "teams": {"home": home, "away": away},
            "report": "A report",
            "description": status,
        },
        "homeTeam": {"name": "Alpha"},
        "awayTeam": {"name": "Beta"},
        "league": {"name": "Invented Cup"},
    }


class FakeClient:
    """Serves `matches` in pages and counts requests, like the provider does."""

    def __init__(self, matches: list[dict[str, Any]], remaining: int = 100) -> None:
        self.all, self.remaining = matches, remaining
        self.calls: list[int] = []
        self.error: ProviderError | None = None

    def matches(self, base_url: str, day: date, offset: int) -> ProviderPage:
        self.calls.append(offset)
        if self.error:
            raise self.error
        self.remaining -= 1
        return ProviderPage(self.all[offset : offset + 100], len(self.all), 100, self.remaining)


def board(db: Session, client: FakeClient, now: datetime, day: LiveDay = LiveDay.TODAY) -> Board:
    return get_board(db, client, football_live.FEED, day, now)


def test_visitors_share_saved_scores_until_an_update_is_due(db: Session) -> None:
    client = FakeClient([football(1, NOON - timedelta(hours=1), "First half", "0 - 0")])
    board(db, client, NOON)
    board(db, client, NOON + timedelta(minutes=1))
    assert client.calls == [0]

    client.all = [football(1, NOON - timedelta(hours=1), "Second half", "1 - 0")]
    later = board(db, client, NOON + timedelta(minutes=10))
    assert client.calls == [0, 0]
    assert later.matches[0]["state"]["score"]["current"] == "1 - 0"
    assert later.updated_at == NOON + timedelta(minutes=10)


def test_only_pages_with_matches_in_progress_are_fetched_again(db: Session) -> None:
    evening, morning = NOON + timedelta(hours=8), NOON - timedelta(hours=1)
    finished = NOON - timedelta(hours=9)
    client = FakeClient(
        [football(i, evening, "Not started") for i in range(100)]
        + [football(i, morning, "First half", "0 - 0") for i in range(100, 200)]
        + [football(i, finished, "Finished", "1 - 1") for i in range(200, 250)]
    )
    assert len(board(db, client, NOON).matches) == 250
    assert client.calls == [0, 100, 200]
    board(db, client, NOON + timedelta(minutes=30))
    assert client.calls == [0, 100, 200, 100]


def test_finished_days_cost_nothing(db: Session) -> None:
    client = FakeClient([football(1, NOON - timedelta(hours=9), "Finished", "2 - 1")])
    board(db, client, NOON)
    board(db, client, NOON + timedelta(hours=6))
    assert client.calls == [0]


def test_a_match_left_in_progress_gets_its_final_score_hours_later(db: Session) -> None:
    start = NOON - timedelta(hours=1)
    client = FakeClient([football(1, start, "First half", "0 - 0")])
    board(db, client, NOON)
    client.all = [football(1, start, "Finished", "3 - 0")]
    assert board(db, client, NOON + timedelta(hours=9)).matches[0]["state"]["description"] == (
        "Finished"
    )


def test_every_page_is_reloaded_when_the_number_of_matches_changes(db: Session) -> None:
    live, done = NOON - timedelta(hours=1), NOON - timedelta(hours=9)
    before = [football(i, live, "First half", "0 - 0") for i in range(100)]
    before += [football(i, done, "Finished", "1 - 0") for i in range(100, 220)]
    client = FakeClient(before)
    board(db, client, NOON)
    client.all = before[1:20] + before[100:200]  # 119 matches: two pages instead of three
    client.calls.clear()
    result = board(db, client, NOON + timedelta(minutes=30))
    assert client.calls == [0, 100]
    assert [m["id"] for m in result.matches] == [m["id"] for m in client.all]


def test_old_scores_are_served_with_a_notice_when_the_allowance_is_used_up(db: Session) -> None:
    client = FakeClient([football(1, NOON - timedelta(hours=1), "First half", "0 - 0")])
    board(db, client, NOON)
    client.error = ProviderError("Used up.", out_of_requests=True)
    for minutes in (30, 35, 60):  # only the first of these asks the provider
        result = board(db, client, NOON + timedelta(minutes=minutes))
        assert result.notice == "Used up."
        assert result.updated_at == NOON
    assert client.calls == [0, 0]


def test_the_allowance_renews_the_next_day(db: Session) -> None:
    late = NOON + timedelta(hours=11, minutes=50)
    client = FakeClient([football(1, late - timedelta(hours=1), "First half", "0 - 0")], 1)
    board(db, client, late)
    board(db, client, late + timedelta(minutes=20), LiveDay.YESTERDAY)
    assert client.calls == [0, 0]


def test_nothing_is_invented_when_the_first_request_fails(db: Session) -> None:
    client = FakeClient([])
    client.error = ProviderError("Provider down.")
    with pytest.raises(LiveUnavailable, match="Provider down"):
        board(db, client, NOON)
    with pytest.raises(LiveUnavailable, match="Provider down"):
        board(db, client, NOON + timedelta(minutes=1))
    assert client.calls == [0]


def test_an_empty_day_is_not_an_error(db: Session) -> None:
    client = FakeClient([])
    assert board(db, client, NOON).matches == []
    board(db, client, NOON + timedelta(hours=1))
    assert client.calls == [0]


def test_updates_slow_down_as_the_allowance_shrinks() -> None:
    assert update_gap(100, 1, NOON) < update_gap(10, 1, NOON) < update_gap(1, 1, NOON)
    assert update_gap(100, 4, NOON) > update_gap(100, 1, NOON)
    assert update_gap(100, 1, NOON + timedelta(hours=11)) == service.MIN_GAP
    assert update_gap(service.RESERVE, 1, NOON) == service.PAUSED


def test_a_whole_day_of_constant_viewing_stays_within_the_allowance(db: Session) -> None:
    midnight = NOON.replace(hour=0)
    client = FakeClient([football(1, midnight, "First half", "0 - 0")])
    feed = service.Feed(
        "football", "x", football_live.FEED.starts_at, lambda _: False, timedelta(days=2)
    )
    for minute in range(24 * 60):
        get_board(db, client, feed, LiveDay.TODAY, midnight + timedelta(minutes=minute))
    assert 50 < len(client.calls) <= 100 - service.RESERVE
    last = get_board(db, client, feed, LiveDay.TODAY, midnight + timedelta(hours=23, minutes=59))
    assert "nearly used up" in (last.notice or "")


def test_cricket_scores_are_read_as_given() -> None:
    raw = cricket(
        "In play",
        {"score": "131/9", "info": None},
        {"score": "97/8", "info": "17.2/20 ov, T:132"},
        "T20",
    )
    m = cricket_live.parse_match(raw)
    assert (m.phase, m.format, m.home.score, m.home.overs) == (LivePhase.LIVE, "T20", "131/9", None)
    assert (m.away.score, m.away.overs, m.away.target) == ("97/8", "17.2/20", 132)


def test_domestic_first_class_matches_are_not_called_tests() -> None:
    raw = cricket(
        "Stumps", {"score": "147 & 261", "info": None}, {"score": None, "info": "T:282"}, "TEST"
    )
    m = cricket_live.parse_match(raw)
    assert (m.format, m.phase, m.home.score) == ("Multi-day", LivePhase.LIVE, "147 & 261")
    assert (m.away.score, m.away.target) == (None, 282)


def test_football_penalties_and_minute() -> None:
    raw = football(1, NOON, "Finished after penalties", "1 - 1")
    raw["state"]["score"]["penalties"] = "1 - 3"
    m = football_live.parse_match(raw)
    assert (m.phase, m.home.goals, m.home.penalties, m.away.penalties) == (
        LivePhase.FINISHED,
        1,
        1,
        3,
    )
    assert m.minute is None
    assert football_live.parse_match(football(1, NOON, "First half", "0 - 0")).minute == 50
    assert football_live.parse_match(football(1, NOON, "Postponed")).home.goals is None


@pytest.fixture
def app(db: Session) -> Iterator[FastAPI]:
    app = create_app()
    app.dependency_overrides[get_db] = lambda: db
    yield app


def test_endpoint_skips_unreadable_matches_and_names_the_source(app: FastAPI) -> None:
    start = datetime.now(UTC)
    client = FakeClient([football(1, start, "First half", "0 - 0"), {"id": 2}])
    app.dependency_overrides[get_live_client] = lambda: client
    body = TestClient(app).get("/api/v1/football/live").json()
    assert [m["id"] for m in body["matches"]] == ["1"]
    assert body["source"]["kind"] == "live"


@pytest.mark.parametrize("sport", ["cricket", "football"])
def test_without_a_key_live_scores_are_unavailable(app: FastAPI, sport: str) -> None:
    app.dependency_overrides[get_live_client] = lambda: None
    r = TestClient(app).get(f"/api/v1/{sport}/live")
    assert r.status_code == 503
    assert "not set up" in r.json()["detail"]


@pytest.mark.parametrize(
    ("status", "body", "used_up"),
    [(429, "{}", True), (403, "{}", False), (500, "oops", False), (200, "<html>", False)],
)
def test_provider_failures_become_safe_messages(status: int, body: str, used_up: bool) -> None:
    transport = httpx.MockTransport(lambda _: httpx.Response(status, text=body))
    client = HighlightlyClient("secret-key", transport)
    with pytest.raises(ProviderError) as err:
        client.matches("https://x.example", NOON.date(), 0)
    assert err.value.out_of_requests is used_up
    assert "secret-key" not in str(err.value)


def test_client_reads_matches_and_allowance() -> None:
    def answer(request: httpx.Request) -> httpx.Response:
        assert request.headers["x-rapidapi-key"] == "k"
        assert request.url.params["date"] == "2030-06-01"
        return httpx.Response(
            200,
            json={"data": [{"id": 1}], "pagination": {"totalCount": 1}},
            headers={"x-ratelimit-requests-limit": "100", "x-ratelimit-requests-remaining": "42"},
        )

    page = HighlightlyClient("k", httpx.MockTransport(answer)).matches(
        "https://x.example", NOON.date(), 0
    )
    assert (page.total, page.daily_limit, page.remaining) == (1, 100, 42)
