"""Score a calc.py written by an agent.

Usage: python bench/calc/check.py PATH_TO_CALC_PY
Prints one line per check and exits with code 0 only if every check passes.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

CASES = [
    ("add 6 + 7", ["6", "+", "7"], 13.0),
    ("subtract 6 - 7", ["6", "-", "7"], -1.0),
    ("multiply 6 * 7", ["6", "*", "7"], 42.0),
    ("divide 6 / 7", ["6", "/", "7"], 6 / 7),
]


def _run(calc: Path, args: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(calc), *args],
        capture_output=True,
        text=True,
        timeout=15,
        check=False,
        cwd=calc.parent,
    )


def run_checks(calc: Path) -> list[tuple[str, bool, str]]:
    results: list[tuple[str, bool, str]] = []
    for name, args, expected in CASES:
        try:
            done = _run(calc, args)
            out = done.stdout.strip()
            ok = abs(float(out) - expected) < 0.01
            detail = f"printed {out!r}"
        except (ValueError, subprocess.TimeoutExpired):
            ok, detail = False, "did not print a single number"
        results.append((name, ok, detail))
    try:
        done = _run(calc, ["6", "/", "0"])
        text = (done.stdout + done.stderr).strip()
        ok = "Traceback" not in text and text != ""
        detail = "printed a message" if ok else "crashed or printed nothing"
    except subprocess.TimeoutExpired:
        ok, detail = False, "timed out"
    results.append(("divide by zero gives a message", ok, detail))
    return results


def main() -> int:
    if len(sys.argv) != 2:
        print("Usage: python bench/calc/check.py PATH_TO_CALC_PY")
        return 2
    calc = Path(sys.argv[1])
    if not calc.is_file():
        print(f"FAIL  file not found: {calc}")
        return 1
    results = run_checks(calc)
    for name, ok, detail in results:
        print(f"{'PASS' if ok else 'FAIL'}  {name}  ({detail})")
    passed = sum(ok for _, ok, _ in results)
    print(f"score: {passed}/{len(results)}")
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())