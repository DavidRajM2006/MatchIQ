"""Tool registry shared by the cricket and football tool modules.

A tool is a Pydantic input model (its JSON Schema is what Claude sees) plus a function
that reads the database through the existing analytics/service code.
"""

import json
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict
from pydantic_core import to_jsonable_python
from sqlalchemy.orm import Session

Sport = Literal["cricket", "football"]

# Tool results go back to Claude as text; this keeps one result from flooding the context.
MAX_RESULT_CHARS = 20_000


class Params(BaseModel):
    """Base for tool inputs: unknown fields are rejected, so typos surface as errors."""

    model_config = ConfigDict(extra="forbid")


@dataclass(frozen=True)
class Tool:
    name: str
    description: str
    params: type[Params]
    run: Callable[[Session, Any], Any]
    sport: Sport
    # Short progress line for the user, e.g. "Looking up cricket players: Rohit".
    status: Callable[[Any], str]

    def definition(self) -> dict[str, Any]:
        schema = self.params.model_json_schema()
        schema.pop("title", None)
        return {
            "name": self.name,
            "description": self.description,
            "input_schema": schema,
            # Streamed requests: let tool input arrive as generated. Inputs are always
            # validated against `params` before the tool runs (see engine.run_tool).
            "eager_input_streaming": True,
        }


def to_json(value: Any) -> str:
    """Compact JSON for a tool result (Pydantic models, possibly nested in lists/dicts)."""
    data = to_jsonable_python(value, exclude_none=True)
    text = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    if len(text) > MAX_RESULT_CHARS:
        text = text[:MAX_RESULT_CHARS] + "…[truncated: narrow the request with filters]"
    return text


def registry(*groups: list[Tool]) -> dict[str, Tool]:
    tools = [t for group in groups for t in group]
    names = [t.name for t in tools]
    if len(names) != len(set(names)):
        raise ValueError("duplicate tool name")
    return {t.name: t for t in tools}
