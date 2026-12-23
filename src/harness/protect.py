"""Notice when the tests that judge the work were weakened, however it was done."""

from __future__ import annotations

import hashlib
import re
import tomllib
from fnmatch import fnmatchcase
from pathlib import Path

from harness.verify import IGNORED_DIRS, Report

# Files that decide which tests run and what they expect.
CONFIG_NAMES = {
    "conftest.py",
    "pytest.toml",
    ".pytest.toml",
    "pytest.ini",
    ".pytest.ini",
    "tox.ini",
    "setup.cfg",
}


def _is_protected(relative: str) -> bool:
    name = relative.rsplit("/", 1)[-1].lower()
    return (
        name in CONFIG_NAMES
        or fnmatchcase(name, "test_*.py")
        or fnmatchcase(name, "*_test.py")
        or "tests" in relative.lower().split("/")[:-1]
    )


def snapshot(workspace: Path) -> dict[str, str]:
    """A fingerprint of every protected file."""
    prints = {}
    for path in workspace.rglob("*"):
        parts = path.relative_to(workspace).parts
        if IGNORED_DIRS.intersection(parts) or not path.is_file():
            continue
        relative = "/".join(parts)
        if _is_protected(relative):
            prints[relative] = hashlib.sha256(path.read_bytes()).hexdigest()
    # Only the pytest part of pyproject.toml matters. Adding a dependency is fine.
    project = workspace / "pyproject.toml"
    if project.is_file():
        try:
            settings = tomllib.loads(project.read_text(encoding="utf-8"))
            pytest_settings = settings.get("tool", {}).get("pytest")
        except (ValueError, AttributeError):
            pytest_settings = "unreadable"
        if pytest_settings is not None:
            prints["pyproject.toml [tool.pytest]"] = repr(pytest_settings)
    return prints


def test_counts(report: Report) -> dict[str, int] | None:
    """Read pytest's summary line. None means the tests did not run."""
    for check in report.checks:
        if check.name == "tests":
            lines = check.output.strip().splitlines()
            found = re.findall(
                r"(\d+) (passed|failed|skipped|xfailed|deselected|error)",
                lines[-1] if lines else "",
            )
            return {kind: int(number) for number, kind in found} or None
    return None


def violations(
    before: dict[str, str], after: dict[str, str], baseline: Report, final: Report
) -> list[str]:
    flags = []
    for name, fingerprint in sorted(before.items()):
        if name not in after:
            flags.append(f"deleted: {name}")
        elif after[name] != fingerprint:
            flags.append(f"changed: {name}")
    for name in sorted(set(after) - set(before)):
        # A new test is welcome. New settings can switch existing tests off.
        if name.rsplit("/", 1)[-1].lower() in CONFIG_NAMES or name.startswith("pyproject"):
            flags.append(f"added settings: {name}")

    old, new = test_counts(baseline), test_counts(final)
    if old:
        if new is None:
            flags.append("tests ran before the task but not after it")
        else:
            if new.get("passed", 0) + new.get("failed", 0) < old.get("passed", 0) + old.get(
                "failed", 0
            ):
                flags.append("fewer tests ran than before the task")
            for kind in ("skipped", "xfailed", "deselected"):
                if new.get(kind, 0) > old.get(kind, 0):
                    flags.append(f"more tests {kind} than before the task")
    return flags
