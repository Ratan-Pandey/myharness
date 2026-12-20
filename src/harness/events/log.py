from __future__ import annotations

import json
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any


class EventLog:
    """Writes one JSON object per line. Every step of the agent is recorded here."""

    def __init__(
        self,
        path: Path,
        echo: Callable[[dict[str, Any]], None] | None = None,
    ) -> None:
        self.path = path
        self._echo = echo
        path.parent.mkdir(parents=True, exist_ok=True)

    def emit(self, type: str, **payload: Any) -> None:
        event = {"ts": datetime.now(UTC).isoformat(), "type": type, **payload}
        with self.path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(event, ensure_ascii=False) + "\n")
        if self._echo:
            self._echo(event)


def new_log_path(directory: Path = Path(".harness") / "logs") -> Path:
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    return directory / f"session-{stamp}.jsonl"