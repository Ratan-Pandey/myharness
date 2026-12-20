from __future__ import annotations

import json
import re
from typing import Any

from harness.gateway.base import ToolCall

ARG_KEYS = ("parameters", "arguments", "args")

# Some models (Qwen family) write calls in this XML-like format when the server
# does not translate them into real tool calls:
#   <tool_call><function=NAME><parameter=KEY>VALUE</parameter></function></tool_call>
XML_CALL = re.compile(r"<tool_call>\s*<function=([\w.\-]+)>(.*?)</function>\s*</tool_call>", re.DOTALL)
XML_PARAM = re.compile(r"<parameter=([\w.\-]+)>(.*?)</parameter>", re.DOTALL)


def _clean_value(value: str) -> str:
    return value.removeprefix("\n").removesuffix("\n")


def _xml_calls(text: str) -> list[ToolCall]:
    calls: list[ToolCall] = []
    for match in XML_CALL.finditer(text):
        name, body = match.group(1), match.group(2)
        args = {k: _clean_value(v) for k, v in XML_PARAM.findall(body)}
        # Unknown tool names are kept on purpose: the registry will reject them with
        # a helpful message, which lets the model correct itself.
        calls.append(ToolCall(id=f"text_call_{len(calls)}", name=name, arguments=args))
    return calls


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
    """Find tool calls that a model wrote as plain text (some models do this)."""
    xml = _xml_calls(text)
    if xml:
        return xml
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