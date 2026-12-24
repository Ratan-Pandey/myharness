"""What the harness remembers about a project between runs. Both files live in .harness/.

notes.md     written by you: conventions, commands to run, decisions.
progress.md  written by the harness after each run, from checks and file changes,
             never from what the model says it did.

The agent cannot write either one: the policy denies .harness, and the sandbox hides it.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from harness.redact import redact

NOTES = "notes.md"
PROGRESS = "progress.md"
MAX_NOTES_CHARS = 2000
RUNS_SHOWN = 3
RUNS_KEPT = 50
MAX_FILES_LISTED = 10


def _file(workspace: Path, name: str) -> Path | None:
    """The memory file, or None if a link would take it outside the project."""
    root = workspace.resolve()
    path = root / ".harness" / name
    return path if path.resolve().is_relative_to(root) else None


def _read(workspace: Path, name: str) -> str:
    path = _file(workspace, name)
    if path is None or not path.is_file():
        return ""
    return path.read_text(encoding="utf-8", errors="replace").strip()


def _runs(text: str) -> list[str]:
    return ["## " + part.strip() for part in ("\n" + text).split("\n## ")[1:]]


def load_memory(workspace: Path) -> str:
    """The text added to the task. Empty if there is nothing to remember."""
    parts = []
    notes = _read(workspace, NOTES)
    if notes:
        if len(notes) > MAX_NOTES_CHARS:
            notes = notes[:MAX_NOTES_CHARS] + "\n...[notes cut off]"
        parts.append(f"PROJECT NOTES (written by the user):\n{notes}")
    runs = _runs(_read(workspace, PROGRESS))[-RUNS_SHOWN:]
    if runs:
        history = "\n".join(runs)
        parts.append(
            "EARLIER RUNS (recorded by the harness, for background only; "
            f"do the task above, not these):\n{history}"
        )
    return redact("\n\n".join(parts))


def record_run(
    workspace: Path, task: str, verdict: str, stopped: str, changed: list[str] | None
) -> None:
    """Append one entry to progress.md and drop the oldest ones."""
    path = _file(workspace, PROGRESS)
    if path is None:
        return
    if changed is None:
        files = "unknown (checkpoints were off)"
    else:
        names = [line.replace("\t", " ") for line in changed]
        files = ", ".join(names[:MAX_FILES_LISTED]) or "none"
        if len(names) > MAX_FILES_LISTED:
            files += f" and {len(names) - MAX_FILES_LISTED} more"
    # One line only, so a task cannot forge a second entry.
    first = " ".join(redact(task).split())[:200]
    entry = (
        f"## {datetime.now():%Y-%m-%d %H:%M} | {verdict} | {stopped}\n"
        f"Task: {first}\nFiles changed: {files}"
    )
    entries = [*_runs(_read(workspace, PROGRESS)), entry][-RUNS_KEPT:]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n\n".join(entries) + "\n", encoding="utf-8")
