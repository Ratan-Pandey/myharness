from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Protocol

import httpx


class ModelAPIError(RuntimeError):
    """A model server answered with an error. The message includes the server's explanation."""


def check_response(r: httpx.Response) -> None:
    if r.status_code >= 400:
        raise ModelAPIError(f"HTTP {r.status_code} from {r.request.url}: {r.text[:800]}")


@dataclass
class ToolCall:
    id: str
    name: str
    arguments: dict[str, Any]


@dataclass
class Message:
    role: str  # "system", "user", "assistant" or "tool"
    content: str = ""
    tool_calls: list[ToolCall] = field(default_factory=list)
    tool_call_id: str | None = None


@dataclass
class Usage:
    prompt_tokens: int = 0
    completion_tokens: int = 0


@dataclass
class ModelResponse:
    message: Message
    usage: Usage
    latency_s: float
    # Optional timings in seconds when the backend reports them (Ollama does):
    # load_s, prompt_eval_s, eval_s
    extra: dict[str, float] = field(default_factory=dict)


class ModelClient(Protocol):
    name: str

    def chat(
        self,
        messages: list[Message],
        tools: list[dict[str, Any]] | None = None,
        max_tokens: int | None = None,
    ) -> ModelResponse: ...


class FakeClient:
    """Returns scripted responses, so the agent loop can be tested without a real model."""

    def __init__(self, script: list[ModelResponse], name: str = "fake") -> None:
        self.name = name
        self._script = list(script)

    def chat(
        self,
        messages: list[Message],
        tools: list[dict[str, Any]] | None = None,
        max_tokens: int | None = None,
    ) -> ModelResponse:
        return self._script.pop(0)