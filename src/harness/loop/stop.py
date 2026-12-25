"""Stop conditions: the same call keeps failing, or the model keeps repeating itself
without changing anything."""

from __future__ import annotations

import json
from typing import Any

REPEAT_HINT = (
    "\nNOTE: you already made this exact call and it failed before. Do not send it again. "
    "Look at the current file or use a different approach."
)


STALL_WARN_EVERY = 3  # warn after this many repeats, and again after as many more
STALL_STOP = 10  # repeats since the last file change that end the run


def call_key(name: str, arguments: dict[str, Any]) -> str:
    return name + json.dumps(arguments, sort_keys=True, default=str)


class StallTracker:
    """Counts calls already made since the last file change. They succeed, so
    RepeatTracker does not see them, but they bring nothing new."""

    def __init__(self) -> None:
        self._seen: set[str] = set()
        self.repeats = 0

    def record(self, name: str, arguments: dict[str, Any]) -> None:
        key = call_key(name, arguments)
        if key in self._seen:
            self.repeats += 1
        self._seen.add(key)

    def reset(self) -> None:
        self._seen.clear()
        self.repeats = 0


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
        key = call_key(name, arguments)
        self._counts[key] = self._counts.get(key, 0) + 1
        return self._counts[key]

    def reset(self) -> None:
        self._counts.clear()
