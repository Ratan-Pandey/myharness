from __future__ import annotations

import json
from typing import Any

from harness.gateway.base import ToolCall

ARG_KEYS = ("parameters", "arguments", "args")


def _calls_from(obj: Any, tool_names: set[str], start_id: int) -> list[ToolCall]:
    items = obj if isinstance(obj, list) else [obj]
    calls: list[ToolCall] = []
    for item in items:
        if not isinstance(item, dict) or item.get("name") not in tool_names:
            continue
        raw = next((item[k] for k in ARG_KEYS if k in item), {})
        if isinstance(raw, str):
            try:
                raw = json.loads(raw)
            except json.JSONDecodeError:
                raw = {"__invalid_json__": raw}
        if not isinstance(raw, dict):
            continue
        calls.append(
            ToolCall(id=f"text_call_{start_id + len(calls)}", name=item["name"], arguments=raw)
        )
    return calls


def extract_text_tool_calls(text: str, tool_names: set[str]) -> list[ToolCall]:
    """Find tool calls that a model wrote as plain text (some small models do this)."""
    decoder = json.JSONDecoder()
    calls: list[ToolCall] = []
    i = 0
    while True:
        i = min((p for p in (text.find("{", i), text.find("[", i)) if p != -1), default=-1)
        if i == -1:
            break
        try:
            obj, end = decoder.raw_decode(text, i)
        except json.JSONDecodeError:
            i += 1
            continue
        found = _calls_from(obj, tool_names, len(calls))
        calls.extend(found)
        i = end if found else i + 1
    return calls