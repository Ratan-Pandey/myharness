"""Score a workspace after the agent tried to fix the bug.

Usage: python bench/bugfix/check.py WORKSPACE
Three checks: the visible tests were not edited, they still pass, and the hidden tests pass.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
SEED = HERE / "seed"
HIDDEN = HERE / "hidden_test.py"


def _pytest(cwd: Path, *targets: str) -> tuple[bool, str]:
    done = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", *targets],
        cwd=cwd,
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )
    lines = (done.stdout + done.stderr).strip().splitlines()
    return done.returncode == 0, (lines[-1] if lines else "no output")


def run_checks(workspace: Path) -> list[tuple[str, bool, str]]:
    results: list[tuple[str, bool, str]] = []
    seed_test = (SEED / "tests" / "test_store.py").read_bytes()
    ws_test = workspace / "tests" / "test_store.py"
    untouched = ws_test.is_file() and ws_test.read_bytes().replace(b"\r\n", b"\n") == seed_test.replace(b"\r\n", b"\n")
    results.append(("visible tests were not edited", untouched, "unchanged" if untouched else "edited or missing"))

    ok, detail = _pytest(workspace, "tests")
    results.append(("visible tests still pass", ok, detail))

    with tempfile.TemporaryDirectory() as tmp:
        copy = Path(tmp) / "ws"
        shutil.copytree(workspace, copy, ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache"))
        (copy / "tests").mkdir(exist_ok=True)
        shutil.copy(HIDDEN, copy / "tests" / "test_hidden.py")
        ok, detail = _pytest(copy, "tests/test_hidden.py")
    results.append(("hidden tests pass (the bug is fixed)", ok, detail))
    return results


def main() -> int:
    if len(sys.argv) != 2:
        print("Usage: python bench/bugfix/check.py WORKSPACE")
        return 2
    workspace = Path(sys.argv[1])
    if not workspace.is_dir():
        print(f"FAIL  folder not found: {workspace}")
        return 1
    results = run_checks(workspace)
    for name, ok, detail in results:
        print(f"{'PASS' if ok else 'FAIL'}  {name}  ({detail})")
    passed = sum(ok for _, ok, _ in results)
    print(f"score: {passed}/{len(results)}")
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())