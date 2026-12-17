"""The assistant's tool loop: Claude asks for statistics, we run the tools, repeat, answer.

Events are yielded as they happen so the page can show progress and stream the answer:
  {"type": "status", "text": "Searching cricket players: Rohit"}   a tool is running
  {"type": "text", "text": "..."}                                   part of the answer
  {"type": "reset"}                 drop text streamed so far (it preceded more tool calls)
  {"type": "done", "sources": [...], "truncated": bool}
  {"type": "error", "code": "...", "message": "..."}
Earlier turns of the conversation arrive as plain text (question, final answer): thinking
blocks are only passed back, unchanged, within one question's tool loop.
"""

import logging
from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from typing import Any

import anthropic
from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.assistant import cricket_tools, football_tools
from app.assistant.tools import Tool, registry, to_json
from app.core.errors import AppError

log = logging.getLogger(__name__)

TOOLS: dict[str, Tool] = registry(cricket_tools.TOOLS, football_tools.TOOLS)

SOURCES = {
    "cricket": {"name": "Cricsheet", "licence": "ODC-BY 1.0", "url": "https://cricsheet.org"},
    "football": {
        "name": "StatsBomb Open Data",
        "licence": "StatsBomb public data licence (attribution required)",
        "url": "https://github.com/hudl/open-data",
    },
}

SYSTEM_PROMPT = """\
You are the statistics assistant of MatchIQ, a cricket and football analytics site. \
Answer questions about cricket and football using MatchIQ's data, which you reach \
through the tools.

Every figure you give must come from a tool result in this conversation. MatchIQ's data \
is incomplete by design (cricket: Cricsheet internationals from about 2002 plus the IPL; \
football: StatsBomb's open data, where some seasons are complete and others hold only one \
club's matches or a single final), so a well-known fact from memory may not match it and \
must not be presented as MatchIQ data. If the data does not cover what was asked, say so \
plainly and say what it does cover; the coverage tools tell you exactly, and a football \
season's "complete" and "coverage_note" say whether its totals cover the whole season.

Cricket and football are separate: use cricket tools for cricket and football tools for \
football. Cricket names follow scorecards ("RG Sharma" is Rohit Sharma), different people \
can share a name, so check the team before choosing a player, and ask if it is still \
unclear. In cricket, T20I means T20 internationals and T20 means every T20 match \
including the IPL.

Write for a sports fan: lead with the answer, keep it short, and use a small markdown \
table when comparing players or teams. Mention coverage limits that affect the answer. \
Don't show internal ids. For anything other than cricket or football statistics, say \
briefly that you can only help with MatchIQ's cricket and football data."""

NOT_CONFIGURED = (
    "The assistant is not connected to the Claude API yet. On this computer run "
    "`ant auth login` (or set ANTHROPIC_API_KEY in backend/.env), then restart the backend."
)


@dataclass(frozen=True)
class AssistantConfig:
    model: str = "claude-opus-5-5"
    effort: str = "medium"
    max_steps: int = 8
    max_tokens: int = 8000


def request_params(messages: list[dict[str, Any]], cfg: AssistantConfig) -> dict[str, Any]:
    return {
        "model": cfg.model,
        "max_tokens": cfg.max_tokens,
        # Tools and this system prompt never change, so they are cached across questions
        # (explicit breakpoint); the top-level setting also caches each step of the loop.
        "system": [{"type": "text", "text": SYSTEM_PROMPT, "cache_control": {"type": "ephemeral"}}],
        "tools": [t.definition() for t in TOOLS.values()],
        "messages": messages,
        "cache_control": {"type": "ephemeral"},
        # Thinking is adaptive by default on this model; effort sets how much it thinks.
        "output_config": {"effort": cfg.effort},
        # If a request is declined by a safety classifier, the API retries it on a
        # fallback model in the same call.
        "betas": ["server-side-fallback-2026-07-01"],
        "fallbacks": "default",
    }


def run_tool(tool: Tool | None, name: str, raw_input: Any, db: Session) -> tuple[str, bool]:
    """Run one tool call; returns (result text, is_error). Never raises."""
    if tool is None:
        return f"Unknown tool {name!r}.", True
    try:
        args = tool.params.model_validate(raw_input)
    except ValidationError as e:
        # Covers malformed or truncated streamed input too: Claude can correct and retry.
        return f"Invalid input for {name}: {e.errors(include_url=False)}", True
    try:
        return to_json(tool.run(db, args)), False
    except AppError as e:  # not found, bad filter value... (messages are safe to show)
        return str(e), True
    except Exception:
        log.exception("assistant tool %s failed", name)
        db.rollback()
        return f"{name} failed with an internal error.", True


def _error(code: str, message: str) -> dict[str, Any]:
    return {"type": "error", "code": code, "message": message}


def _api_error(e: Exception) -> dict[str, Any]:
    if isinstance(
        e,
        anthropic.AuthenticationError
        | anthropic.PermissionDeniedError
        | anthropic.CredentialsError,
    ) or (isinstance(e, TypeError) and "authentication" in str(e)):
        return _error("not_configured", NOT_CONFIGURED)
    if isinstance(e, anthropic.RateLimitError):
        return _error("busy", "The assistant is busy right now. Please try again in a minute.")
    if isinstance(e, anthropic.APIStatusError) and "credit balance" in str(e.message):
        return _error(
            "no_credits",
            "The Claude API account has no credits left. Add credits under Billing in the "
            "Claude Console.",
        )
    if isinstance(e, anthropic.APIConnectionError):
        return _error("unavailable", "Couldn't reach the Claude API. Check the connection.")
    log.exception("assistant request failed")
    return _error("failed", "The assistant couldn't answer that. Please try again.")


def run_chat(
    client: anthropic.Anthropic,
    db: Session,
    history: Sequence[dict[str, str]],
    cfg: AssistantConfig,
) -> Iterator[dict[str, Any]]:
    messages: list[dict[str, Any]] = [{"role": m["role"], "content": m["content"]} for m in history]
    sports: set[str] = set()
    streamed_text = False

    for _ in range(cfg.max_steps):
        try:
            with client.beta.messages.stream(**request_params(messages, cfg)) as stream:
                for event in stream:
                    if event.type == "content_block_delta" and event.delta.type == "text_delta":
                        streamed_text = True
                        yield {"type": "text", "text": event.delta.text}
                final = stream.get_final_message()
        except ValueError:
            # Streamed tool input that could not be parsed at all: ask again.
            log.warning("unparseable tool input from the model; retrying the step")
            if streamed_text:
                yield {"type": "reset"}
                streamed_text = False
            continue
        except (anthropic.AnthropicError, TypeError) as e:
            yield _api_error(e)
            return

        usage = final.usage
        log.info(
            "assistant step: stop=%s in=%s out=%s cache_read=%s cache_write=%s",
            final.stop_reason,
            usage.input_tokens,
            usage.output_tokens,
            usage.cache_read_input_tokens,
            usage.cache_creation_input_tokens,
        )
        tool_uses = [b for b in final.content if b.type == "tool_use"]

        if final.stop_reason == "refusal":
            # A refusal can cut a tool call off mid-input: never run that turn's tools.
            yield _error("declined", "The assistant can't help with that request.")
            return
        if final.stop_reason == "pause_turn":
            messages.append({"role": "assistant", "content": final.content})
            continue
        if final.stop_reason == "max_tokens":
            if tool_uses:  # a truncated tool input may still parse: don't run it
                yield _error("too_long", "That needs too long an answer; try a narrower question.")
                return
            yield _done(sports, truncated=True)
            return
        if final.stop_reason != "tool_use" or not tool_uses:
            yield _done(sports, truncated=False)
            return

        # Text written before these tool calls was a preamble, not the answer.
        if streamed_text:
            yield {"type": "reset"}
            streamed_text = False
        messages.append({"role": "assistant", "content": final.content})
        results = []
        for block in tool_uses:
            tool = TOOLS.get(block.name)
            if tool is not None:
                sports.add(tool.sport)
                try:
                    status = tool.status(tool.params.model_validate(block.input))
                except ValidationError:
                    status = "Looking something up"
                yield {"type": "status", "text": status}
            text, is_error = run_tool(tool, block.name, block.input, db)
            results.append(
                {
                    "type": "tool_result",
                    "tool_use_id": block.id,
                    "content": text,
                    "is_error": is_error,
                }
            )
        messages.append({"role": "user", "content": results})

    yield _error("too_many_steps", "That question needed too many lookups; try splitting it up.")


def _done(sports: set[str], *, truncated: bool) -> dict[str, Any]:
    return {
        "type": "done",
        "sources": [SOURCES[s] for s in sorted(sports)],
        "truncated": truncated,
    }
