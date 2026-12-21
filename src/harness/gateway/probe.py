from __future__ import annotations

from typing import Any

from harness.gateway.base import Message, ModelClient, ModelResponse
from harness.gateway.profiles import ModelProfile

ADD_TOOL: dict[str, Any] = {
    "type": "function",
    "function": {
        "name": "add",
        "description": "Add two integers.",
        "parameters": {
            "type": "object",
            "properties": {"a": {"type": "integer"}, "b": {"type": "integer"}},
            "required": ["a", "b"],
        },
    },
}


def _tool_call_is_correct(resp: ModelResponse) -> bool:
    calls = resp.message.tool_calls
    if not calls or calls[0].name != "add":
        return False
    try:
        args = {k: int(v) for k, v in calls[0].arguments.items()}
    except (TypeError, ValueError):
        return False
    return args == {"a": 17, "b": 25}


def _gen_tps(resp: ModelResponse) -> float | None:
    n = resp.usage.completion_tokens
    seconds = resp.extra.get("eval_s") or resp.latency_s
    return round(n / seconds, 1) if n and seconds else None


def _prompt_tps(resp: ModelResponse) -> float | None:
    seconds = resp.extra.get("prompt_eval_s")
    n = resp.usage.prompt_tokens
    return round(n / seconds, 1) if n and seconds else None


def long_prompt(items: int = 150) -> str:
    # Unique numbers, so a prompt cache cannot reuse earlier work.
    body = " ".join(f"Item {i} has value {(i * 7919) % 1000}." for i in range(items))
    return body + "\nReply with the single word DONE."


def run_probe(client: ModelClient, provider: str) -> ModelProfile:
    # 1. Warm-up: loads the model so load time does not pollute the speed numbers.
    client.chat([Message(role="user", content="Say OK.")], max_tokens=4)

    # 2. Tool calling.
    tool_resp = client.chat(
        [Message(role="user", content="Use the add tool to add 17 and 25.")],
        tools=[ADD_TOOL],
        max_tokens=1024,
    )
    native_tools = _tool_call_is_correct(tool_resp)
    recovered = bool(tool_resp.extra.get("recovered_tool_call"))

    # 3. Prompt-reading speed on a long prompt.
    long_resp = client.chat([Message(role="user", content=long_prompt())], max_tokens=8)

    # 4. Generation speed.
    gen_resp = client.chat(
        [Message(role="user", content="Count from 1 to 60, separated by spaces.")],
        max_tokens=96,
    )

    return ModelProfile(
        name=client.name,
        provider=provider,
        native_tools=native_tools,
        gen_tps=_gen_tps(gen_resp),
        prompt_tps=_prompt_tps(long_resp),
        tested_prompt_tokens=long_resp.usage.prompt_tokens or None,
        notes="tool call recovered from a provider error (tool_use_failed)" if recovered else "",
    )