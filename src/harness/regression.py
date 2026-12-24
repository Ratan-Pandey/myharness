"""Failure memory: every bug leaves a test behind, so it cannot come back unnoticed.

A bug is handled in two runs. First the agent may only write a test, and the harness
itself checks that the test fails. Then it fixes the code, and the test is protected.
"""

from __future__ import annotations

import re
from collections.abc import Callable

from harness.verify import Check, Report

FOLDER = "tests/regressions/"
# A strict name: the path goes into a shell command.
TEST_FILE = re.compile(r"A\t(tests/regressions/test_\w+\.py)")


def reproduce_task(bug: str) -> str:
    return (
        f"Bug report:\n{bug}\n\n"
        "Do NOT fix the bug yet. First reproduce it: create ONE new pytest file named "
        f"{FOLDER}test_<short_name>.py with a test that asserts the CORRECT behaviour, so it "
        "fails on the current code. Do not change any other file. Then reply that it is ready."
    )


def fix_task(bug: str, test_path: str) -> str:
    return (
        f"Bug report:\n{bug}\n\n"
        f"The test {test_path} reproduces this bug and fails now. Fix the code so that it "
        "passes, together with the other tests. Do not edit the test."
    )


def check_reproduction(changed: list[str], runner: Callable[[str], str]) -> tuple[Report, str]:
    """Pass only if exactly one new regression test was added and it fails.

    Returns the report and the test's path ("" if there is no acceptable test).
    """

    def reject(why: str) -> tuple[Report, str]:
        return Report("checks_failed", [], message=f"The bug is not reproduced yet. {why}"), ""

    match = TEST_FILE.fullmatch(changed[0]) if len(changed) == 1 else None
    if not match:
        found = ", ".join(line.replace("\t", " ") for line in changed) or "nothing"
        return reject(
            f"The only change must be one new file {FOLDER}test_<name>.py, using letters, "
            f"digits and underscores. Changed now: {found}."
        )
    path = match[1]
    command = f"python -m pytest -q -p no:cacheprovider {path}"
    result = runner(command)
    first = result.partition("\n")[0]
    # pytest: 0 passed, 1 a test failed, 2 could not even import, 5 no tests found
    if first == "exit code 1":
        return Report("checks_passed", [Check("reproduces", command, "passed", result)]), path
    if first == "exit code 0":
        return reject(f"{path} passes on the current code, so it does not show the bug.")
    return reject(f"{path} did not run as a failing test:\n{result[-1500:]}")
