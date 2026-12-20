from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any


@dataclass
class Tool:
    name: str
    description: str
    parameters: dict[str, Any]  # JSON schema
    risk: str  # "read", "write" or "exec"
    handler: Callable[..., str]


class ToolRegistry:
    def __init__(self, tools: list[Tool]) -> None:
        self._tools = {t.name: t for t in tools}

    def schemas(self) -> list[dict[str, Any]]:
        return [
            {
                "type": "function",
                "function": {
                    "name": t.name,
                    "description": t.description,
                    "parameters": t.parameters,
                },
            }
            for t in self._tools.values()
        ]

    def get(self, name: str) -> Tool | None:
        return self._tools.get(name)

    def run(self, name: str, args: dict[str, Any]) -> str:
        tool = self._tools.get(name)
        if tool is None:
            known = ", ".join(self._tools)
            return f"ERROR: unknown tool '{name}'. Available tools: {known}."
        if "__invalid_json__" in args:
            return "ERROR: your tool arguments were not valid JSON. Send them again as a JSON object."
        try:
            return tool.handler(**args)
        except TypeError as e:
            return f"ERROR: wrong arguments for {name}: {e}"
        except Exception as e:  # noqa: BLE001 - tool errors go back to the model, not the user
            return f"ERROR: {type(e).__name__}: {e}"