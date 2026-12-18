"""HTTP client for Highlightly (https://highlightly.net). The only code that knows its API."""

import logging
from dataclasses import dataclass
from datetime import date
from functools import lru_cache
from typing import Any, Protocol

import httpx2 as httpx

from app.core.config import get_settings

logger = logging.getLogger("matchiq.live")

PAGE_SIZE = 100  # the provider's maximum


class ProviderError(Exception):
    """The provider could not answer. The message is safe to show to visitors."""

    def __init__(self, message: str, *, out_of_requests: bool = False) -> None:
        super().__init__(message)
        self.out_of_requests = out_of_requests


@dataclass(frozen=True)
class ProviderPage:
    matches: list[dict[str, Any]]
    total: int
    daily_limit: int | None
    remaining: int | None


class LiveClient(Protocol):
    def matches(self, base_url: str, day: date, offset: int) -> ProviderPage: ...


def _int_header(response: httpx.Response, name: str) -> int | None:
    value = response.headers.get(name, "")
    return int(value) if value.isdigit() else None


class HighlightlyClient:
    def __init__(self, api_key: str, transport: httpx.BaseTransport | None = None) -> None:
        self._http = httpx.Client(
            headers={"x-rapidapi-key": api_key, "Accept": "application/json"},
            timeout=15,
            transport=transport,
        )

    def matches(self, base_url: str, day: date, offset: int) -> ProviderPage:
        params: dict[str, str | int] = {
            "date": day.isoformat(),
            "limit": PAGE_SIZE,
            "offset": offset,
        }
        try:
            res = self._http.get(f"{base_url}/matches", params=params)
        except httpx.HTTPError as exc:
            logger.warning("Live provider unreachable: %s", type(exc).__name__)
            raise ProviderError("The live score provider could not be reached.") from exc
        if res.status_code == 429:
            raise ProviderError(
                "Today's live score allowance has been used up.", out_of_requests=True
            )
        if res.status_code in (401, 403):
            raise ProviderError("The live score provider rejected MatchIQ's API key.")
        if res.status_code != 200:
            logger.warning("Live provider answered HTTP %s", res.status_code)
            raise ProviderError("The live score provider returned an error.")
        try:
            body = res.json()
            matches, total = body["data"], int(body["pagination"]["totalCount"])
            if not isinstance(matches, list):
                raise TypeError("data is not a list")
        except (ValueError, KeyError, TypeError) as exc:
            logger.warning("Live provider sent an unexpected response: %r", exc)
            raise ProviderError("The live score provider sent an unexpected response.") from exc
        return ProviderPage(
            matches=matches,
            total=total,
            daily_limit=_int_header(res, "x-ratelimit-requests-limit"),
            remaining=_int_header(res, "x-ratelimit-requests-remaining"),
        )


@lru_cache
def get_live_client() -> LiveClient | None:
    """None when no key is configured: live scores are then simply switched off."""
    key = get_settings().highlightly_api_key
    return HighlightlyClient(key.get_secret_value()) if key and key.get_secret_value() else None
