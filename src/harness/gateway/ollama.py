from __future__ import annotations

import time
from typing import Any

import httpx

from harness.gateway.base import Message, ModelResponse, ToolCall, Usage, check_response


def _to_wire(m: Message) -> dict[str, Any]:
    wire: dict[str, Any] = {"role": m.role, "content": m.content}
    if m.tool_calls:
        wire["tool_calls"] = [
            {"function": {"name": c.name, "arguments": c.arguments}} for c in m.tool_calls
        ]
    return wire


class OllamaClient:
    def __init__(
        self,
        model: str,
        host: str = "http://localhost:11434",
        http: httpx.Client | None = None,
    ) -> None:
        self.name = model
        self._host = host
        self._http = http or httpx.Client(timeout=600.0)

    def chat(
        self,
        messages: list[Message],
        tools: list[dict[str, Any]] | None = None,
        max_tokens: int | None = None,
    ) -> ModelResponse:
        payload: dict[str, Any] = {
            "model": self.name,
            "messages": [_to_wire(m) for m in messages],
            "stream": False,
        }
        if tools:
            payload["tools"] = tools
        if max_tokens:
            payload["options"] = {"num_predict": max_tokens}
        start = time.perf_counter()
        r = self._http.post(f"{self._host}/api/chat", json=payload)
        check_response(r)
        data = r.json()
        msg = data["message"]
        calls = [
            ToolCall(
                id=f"call_{i}",
                name=c["function"]["name"],
                arguments=c["function"]["arguments"],
            )
            for i, c in enumerate(msg.get("tool_calls") or [])
        ]
        extra = {
            key: data[field] / 1e9
            for key, field in (
                ("load_s", "load_duration"),
                ("prompt_eval_s", "prompt_eval_duration"),
                ("eval_s", "eval_duration"),
            )
            if field in data
        }
        return ModelResponse(
            message=Message(role="assistant", content=msg.get("content", ""), tool_calls=calls),
            usage=Usage(data.get("prompt_eval_count", 0), data.get("eval_count", 0)),
            latency_s=time.perf_counter() - start,
            extra=extra,
        )