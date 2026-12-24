"""The harness checks the work itself. The model saying "done" is not evidence."""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import asdict, dataclass
from pathlib import Path

from harness.redact import redact

Runner = Callable[[str], str]  # returns "exit code N" and the output, or "ERROR: ..."

# Only real breakage (syntax errors, undefined names), not style. --isolated ignores the
# project's own settings, so the agent cannot switch the check off.
LINT = "ruff check --isolated --no-cache --select E9,F63,F7,F82 ."
TESTS = "python -m pytest -q -p no:cacheprovider"
IGNORED_DIRS = {".venv", "venv", "node_modules", "__pycache__", ".git", ".harness"}


@dataclass
class Check:
    name: str
    command: str
    status: str  # "passed", "failed" or "skipped"
    output: str


@dataclass
class Report:
    status: str  # "checks_passed", "checks_failed", "review_failed" or "unverified"
    checks: list[Check]
    review: dict | None = None
    message: str = ""  # replaces the standard feedback, if set

    @property
    def failed(self) -> bool:
        return self.status in ("checks_failed", "review_failed")

    def feedback(self) -> str:
        if self.message:
            return self.message
        if self.status == "review_failed" and self.review:
            return (
                "A reviewer who saw only the task and your diff rejected the change:\n"
                f"{self.review['reason']}\n"
                "Fix it if the reviewer is right. If not, say why and change nothing."
            )
        parts = [f"$ {c.command}\n{c.output[-1500:]}" for c in self.checks if c.status == "failed"]
        return (
            "The harness ran its own checks and they failed. Fix the code, not the tests.\n\n"
            + "\n\n".join(parts)
        )


def _python_files(workspace: Path) -> list[Path]:
    return [
        p for p in workspace.rglob("*.py")
        if not IGNORED_DIRS.intersection(p.relative_to(workspace).parts)
    ]


def _run(name: str, command: str, runner: Runner) -> Check:
    result = redact(runner(command))
    first, _, body = result.partition("\n")
    if first.startswith("exit code "):
        code = first.removeprefix("exit code ")
        missing = "not recognized" in body or "not found" in body
        if code == "0":
            # pytest also exits 0 when every test was skipped, which proves nothing
            status = "skipped" if name == "tests" and " passed" not in body else "passed"
        elif name == "lint" and (code in ("127", "9009") or (missing and "ruff" in body)) or name == "tests" and code == "5":
            status = "skipped"
        else:
            status = "failed"
    else:
        status = "failed" if "timed out" in first or "too much output" in first else "skipped"
        body = result
    return Check(name, command, status, body[-4000:])


def run_checks(workspace: Path, runner: Runner, extra_command: str = "") -> Report:
    files = _python_files(workspace)
    checks = []
    if files:
        checks.append(_run("lint", LINT, runner))
    if any(p.name.startswith("test_") or p.stem.endswith("_test") for p in files):
        checks.append(_run("tests", TESTS, runner))
    if extra_command:
        checks.append(_run("custom", extra_command, runner))
    if any(c.status == "failed" for c in checks):
        return Report("checks_failed", checks)
    # Lint alone does not show that anything works.
    proven = any(c.status == "passed" and c.name != "lint" for c in checks)
    return Report("checks_passed" if proven else "unverified", checks)


def verdict(report: Report, changed: list[str] | None, flags: list[str] | None = None) -> str:
    """Weakened tests beat everything. Passing checks on untouched files prove nothing."""
    if flags:
        return "tests_changed"
    if report.status == "checks_passed" and changed == []:
        return "unverified"
    return report.status


def write_proof(
    path: Path,
    report: Report,
    changed: list[str] | None,
    flags: list[str] | None = None,
    **facts: object,
) -> str:
    result = verdict(report, changed, flags)
    # A run that hit a limit did not finish, even if the existing tests still pass.
    if result == "checks_passed" and facts.get("stopped", "done") != "done":
        result = "incomplete"
    record = {
        "verdict": result, **facts, "files_changed": changed, "test_flags": flags,
        "checks": [asdict(c) for c in report.checks],
        "review": report.review,
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(record, indent=2, ensure_ascii=False), encoding="utf-8")
    return result
