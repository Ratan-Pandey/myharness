"""Stop condition: the model keeps making the same call and it keeps failing."""

from __future__ import annotations

import json
from typing import Any

REPEAT_HINT = (
    "\nNOTE: you already made this exact call and it failed before. Do not send it again. "
    "Look at the current file or use a different approach."
)


def call_failed(result: str) -> bool:
    """True for a tool error or a command that returned a non-zero exit code."""
    if result.startswith("ERROR"):
        return True
    return result.startswith("exit code ") and result.partition("\n")[0] != "exit code 0"


class RepeatTracker:
    """Counts identical failing calls. A successful file change resets the counts."""

    def __init__(self, limit: int = 3) -> None:
        self.limit = limit  # 0 switches the rule off
        self._counts: dict[str, int] = {}

    def record(self, name: str, arguments: dict[str, Any], failed: bool) -> int:
        """Return how many times this exact call has failed (0 if it did not fail)."""
        if not self.limit or not failed:
            return 0
        key = name + json.dumps(arguments, sort_keys=True, default=str)
        self._counts[key] = self._counts.get(key, 0) + 1
        return self._counts[key]

    def reset(self) -> None:
        self._counts.clear()
