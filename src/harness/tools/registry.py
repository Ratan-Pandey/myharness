from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from harness.tools.diff import Change


@dataclass
class Tool:
    name: str
    description: str
    parameters: dict[str, Any]  # JSON schema
    risk: str  # "read", "write" or "exec"
    handler: Callable[..., str]
    # For write tools: what would change, or an error message, without changing anything.
    plan: Callable[..., Change | str] | None = None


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

    def names(self) -> set[str]:
        return set(self._tools)

    def validate(self, name: str, args: dict[str, Any]) -> str | None:
        """Return an error message for the model if the call is wrong, else None."""
        tool = self._tools.get(name)
        if tool is None:
            known = ", ".join(self._tools)
            return f"ERROR: unknown tool '{name}'. Available tools: {known}."
        if "__invalid_json__" in args:
            return "ERROR: your tool arguments were not valid JSON. Send them again as a JSON object."
        props = tool.parameters.get("properties", {})
        required = tool.parameters.get("required", [])
        unexpected = [k for k in args if k not in props]
        missing = [k for k in required if k not in args]
        if unexpected or missing:
            problems = []
            if unexpected:
                problems.append("unexpected: " + ", ".join(unexpected))
            if missing:
                problems.append("missing: " + ", ".join(missing))
            expected = ", ".join(f"{k} ({v.get('type', 'any')})" for k, v in props.items())
            return (
                f"ERROR: wrong arguments for {name} ({'; '.join(problems)}). "
                f"Expected arguments: {expected}. Call it again using exactly these names."
            )
        return None

    def plan(self, name: str, args: dict[str, Any]) -> Change | str | None:
        """Preview a write. None means this tool has no preview."""
        tool = self._tools.get(name)
        if tool is None or tool.plan is None:
            return None
        try:
            return tool.plan(**args)
        except Exception as e:  # noqa: BLE001 - same handling as run
            return f"ERROR: {type(e).__name__}: {e}"

    def run(self, name: str, args: dict[str, Any]) -> str:
        error = self.validate(name, args)
        if error:
            return error
        tool = self._tools[name]
        try:
            return tool.handler(**args)
        except TypeError as e:
            return f"ERROR: wrong arguments for {name}: {e}"
        except Exception as e:  # noqa: BLE001 - tool errors go back to the model, not the user
            return f"ERROR: {type(e).__name__}: {e}"