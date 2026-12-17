from typing import Literal

from pydantic import BaseModel, Field, model_validator


class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=20_000)


class ChatRequest(BaseModel):
    """The conversation so far, oldest first, ending with the new question."""

    messages: list[ChatMessage] = Field(min_length=1, max_length=20)

    @model_validator(mode="after")
    def _check_turns(self) -> "ChatRequest":
        for i, m in enumerate(self.messages):
            if m.role != ("user" if i % 2 == 0 else "assistant"):
                raise ValueError("messages must alternate user, assistant, user, ...")
        last = self.messages[-1]
        if last.role != "user":
            raise ValueError("the last message must be the user's question")
        if len(last.content) > 1000:
            raise ValueError("questions are limited to 1000 characters")
        return self


class AssistantStatus(BaseModel):
    enabled: bool
    model: str
    tools: int
