"""POST /assistant/chat streams the answer as server-sent events; GET /assistant/status."""

import json
from collections.abc import Callable, Iterator
from functools import lru_cache
from typing import Any

import anthropic
from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse, StreamingResponse
from sqlalchemy.orm import Session

from app.assistant.engine import TOOLS, AssistantConfig, run_chat
from app.assistant.ratelimit import RateLimiter
from app.assistant.schemas import AssistantStatus, ChatRequest
from app.core.config import Settings, get_settings
from app.core.db import get_session_factory
from app.core.errors import problem

router = APIRouter(prefix="/assistant", tags=["assistant"])


@lru_cache
def get_claude_client() -> anthropic.Anthropic:
    """API key from settings (backend/.env) if given, else the SDK's own resolution:
    ANTHROPIC_API_KEY in the environment, or the `ant auth login` profile."""
    key = get_settings().anthropic_api_key
    return anthropic.Anthropic(api_key=key.get_secret_value()) if key else anthropic.Anthropic()


@lru_cache
def get_rate_limiter() -> RateLimiter:
    return RateLimiter(get_settings().assistant_requests_per_hour)


def _sse(event: dict[str, Any]) -> str:
    return f"event: {event['type']}\ndata: {json.dumps(event, ensure_ascii=False)}\n\n"


@router.get("/status", response_model=AssistantStatus)
def status(settings: Settings = Depends(get_settings)) -> AssistantStatus:
    return AssistantStatus(
        enabled=settings.assistant_enabled, model=settings.assistant_model, tools=len(TOOLS)
    )


@router.post(
    "/chat",
    response_class=StreamingResponse,
    responses={200: {"content": {"text/event-stream": {}}}, 429: {}, 503: {}},
)
def chat(
    body: ChatRequest,
    request: Request,
    settings: Settings = Depends(get_settings),
    client: anthropic.Anthropic = Depends(get_claude_client),
    limiter: RateLimiter = Depends(get_rate_limiter),
    session_factory: Callable[[], Session] = Depends(get_session_factory),
) -> Any:
    """Answer a question with Claude, using MatchIQ's statistics tools.

    The response is a stream of server-sent events: `status` (a lookup is running),
    `text` (part of the answer), `reset` (discard text so far), `done` (with the data
    sources used) or `error`. Answers are AI-generated from MatchIQ's data.
    """
    if not settings.assistant_enabled:
        return problem(503, "The assistant is turned off on this server.")
    wait = limiter.check(request.client.host if request.client else "unknown")
    if wait is not None:
        response: JSONResponse = problem(
            429, "Question limit reached for this hour. Please try again later."
        )
        response.headers["Retry-After"] = str(int(wait) + 1)
        return response

    cfg = AssistantConfig(
        model=settings.assistant_model,
        effort=settings.assistant_effort,
        max_steps=settings.assistant_max_steps,
    )
    history = [m.model_dump() for m in body.messages]

    def events() -> Iterator[str]:
        db = session_factory()
        try:
            for event in run_chat(client, db, history, cfg):
                yield _sse(event)
        finally:
            db.close()

    return StreamingResponse(
        events(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
