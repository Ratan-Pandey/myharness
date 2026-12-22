"""A planned file change: the same object is shown for approval and then written."""

from __future__ import annotations

import difflib
from dataclasses import dataclass
from pathlib import Path


def visible(text: str) -> str:
    """Show control and hidden characters as escapes, so text cannot disguise itself."""
    return "".join(c if c.isprintable() or c == "\t" else repr(c)[1:-1] for c in text)


def newline_of(path: Path) -> str:
    """The line ending an existing file uses, so an edit does not rewrite every line."""
    return "\r\n" if path.is_file() and b"\r\n" in path.read_bytes() else "\n"


def _lines(text: str) -> list[str]:
    lines = text.split("\n")
    if lines[-1] == "":
        return lines[:-1]
    return [*lines, "\\ No newline at end of file"]


@dataclass
class Change:
    name: str  # path relative to the project, for display
    target: Path
    before: str | None  # None: the file does not exist yet
    after: str
    newline: str = "\n"

    def apply(self) -> None:
        self.target.parent.mkdir(parents=True, exist_ok=True)
        self.target.write_text(self.after, encoding="utf-8", newline=self.newline)

    def diff(self) -> str:
        old = [] if self.before is None else _lines(self.before)
        source = "/dev/null" if self.before is None else f"a/{self.name}"
        lines = difflib.unified_diff(
            old, _lines(self.after), source, f"b/{self.name}", lineterm=""
        )
        return "\n".join(visible(line) for line in lines) or "(no change to the text)"
