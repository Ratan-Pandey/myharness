from __future__ import annotations

import json
import os
import time
from collections.abc import Callable
from typing import Any

import httpx

from harness.gateway.base import Message, ModelResponse, ToolCall, Usage, check_response
from harness.gateway.toolcall_fallback import extract_text_tool_calls

RETRY_STATUS = {429, 500, 502, 503}


def _to_wire(m: Message) -> dict[str, Any]:
    wire: dict[str, Any] = {"role": m.role, "content": m.content}
    if m.tool_calls:
        wire["tool_calls"] = [
            {
                "id": c.id,
                "type": "function",
                "function": {"name": c.name, "arguments": json.dumps(c.arguments)},
            }
            for c in m.tool_calls
        ]
    if m.role == "tool" and m.tool_call_id:
        wire["tool_call_id"] = m.tool_call_id
    return wire


def _parse_args(raw: Any) -> dict[str, Any]:
    if isinstance(raw, dict):
        return raw
    try:
        value = json.loads(raw or "{}")
    except json.JSONDecodeError:
        return {"__invalid_json__": str(raw)}
    return value if isinstance(value, dict) else {"__invalid_json__": str(raw)}


def _recover_failed_tool_call(
    r: httpx.Response, tool_names: set[str], started: float
) -> ModelResponse | None:
    """Some servers (Groq) reject a model's tool call with HTTP 400 'tool_use_failed' but include
    what the model wrote. If that text holds a valid call, use it instead of failing."""
    if r.status_code != 400 or not tool_names:
        return None
    try:
        error = r.json()["error"]
    except (ValueError, KeyError, TypeError):
        return None
    if not isinstance(error, dict) or error.get("code") != "tool_use_failed":
        return None
    calls = extract_text_tool_calls(str(error.get("failed_generation") or ""), tool_names)
    if not calls:
        return None
    return ModelResponse(
        message=Message(role="assistant", content="", tool_calls=calls),
        usage=Usage(),
        latency_s=time.perf_counter() - started,
        extra={"recovered_tool_call": 1.0},
    )


class OpenAICompatClient:
    """Works with any provider that offers an OpenAI-style /chat/completions endpoint."""

    def __init__(
        self,
        model: str,
        base_url: str,
        api_key_env: str,
        http: httpx.Client | None = None,
        max_retries: int = 3,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self.name = model
        self._url = base_url.rstrip("/") + "/chat/completions"
        self._key_env = api_key_env
        self._http = http or httpx.Client(timeout=120.0)
        self._max_retries = max_retries
        self._sleep = sleep

    def chat(
        self,
        messages: list[Message],
        tools: list[dict[str, Any]] | None = None,
        max_tokens: int | None = None,
    ) -> ModelResponse:
        key = os.environ.get(self._key_env)
        if not key:
            raise RuntimeError(f"Set the {self._key_env} environment variable first.")
        payload: dict[str, Any] = {
            "model": self.name,
            "messages": [_to_wire(m) for m in messages],
        }
        tool_names = {t["function"]["name"] for t in tools or []}
        if tools:
            payload["tools"] = tools
            payload["tool_choice"] = "auto"
        if max_tokens:
            payload["max_tokens"] = max_tokens
        headers = {"Authorization": f"Bearer {key}"}
        start = time.perf_counter()
        for attempt in range(self._max_retries + 1):
            r = self._http.post(self._url, json=payload, headers=headers)
            if r.status_code in RETRY_STATUS and attempt < self._max_retries:
                self._sleep(min(2**attempt, 20))
                continue
            recovered = _recover_failed_tool_call(r, tool_names, start)
            if recovered:
                return recovered
            check_response(r)
            break
        data = r.json()
        msg = data["choices"][0]["message"]
        calls = [
            ToolCall(
                id=c.get("id") or f"call_{i}",
                name=c["function"]["name"],
                arguments=_parse_args(c["function"].get("arguments")),
            )
            for i, c in enumerate(msg.get("tool_calls") or [])
        ]
        usage = data.get("usage") or {}
        return ModelResponse(
            message=Message(role="assistant", content=msg.get("content") or "", tool_calls=calls),
            usage=Usage(usage.get("prompt_tokens", 0), usage.get("completion_tokens", 0)),
            latency_s=time.perf_counter() - start,
        )