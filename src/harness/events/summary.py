from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def summarize(path: Path) -> dict[str, Any]:
    """Turn one session log (JSON lines) into the numbers used to compare runs."""
    events = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    responses = [e for e in events if e["type"] == "model_response"]
    results = [e for e in events if e["type"] == "tool_result"]
    task = next((e for e in events if e["type"] == "task"), {})
    stop = next((e for e in reversed(events) if e["type"] == "stop"), None)
    return {
        "log": path.name,
        "model": task.get("model", "?"),
        "stopped": stop["reason"] if stop else "unfinished",
        "steps": len(responses),
        "tokens_in": sum(e["prompt_tokens"] for e in responses),
        "tokens_out": sum(e["completion_tokens"] for e in responses),
        "model_seconds": round(sum(e["latency_s"] for e in responses), 1),
        "tool_calls": len(results),
        "tool_errors": sum(1 for e in results if e["result"].startswith("ERROR")),
        "commands_run": sum(1 for e in results if e["tool"] == "run_command" and e["approved"]),
        "nudges": sum(1 for e in events if e["type"] == "nudge"),
        "text_tool_calls": sum(1 for e in events if e["type"] == "fallback_tool_call"),
    }


COLUMNS = [
    ("log", "log"),
    ("model", "model"),
    ("stopped", "stopped"),
    ("steps", "steps"),
    ("tokens_in", "tokens in"),
    ("tokens_out", "tokens out"),
    ("model_seconds", "model s"),
    ("tool_calls", "tool calls"),
    ("tool_errors", "tool errors"),
    ("commands_run", "commands"),
    ("nudges", "nudges"),
    ("text_tool_calls", "text calls"),
]


def markdown_table(rows: list[dict[str, Any]]) -> str:
    header = "| " + " | ".join(title for _, title in COLUMNS) + " |"
    divider = "|" + "|".join("---" for _ in COLUMNS) + "|"
    body = ["| " + " | ".join(str(row[key]) for key, _ in COLUMNS) + " |" for row in rows]
    return "\n".join([header, divider, *body])