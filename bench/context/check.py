"""Score a context run: was the work done, and how much of the project was opened?

Usage: python bench/context/check.py WORKSPACE TASK     (TASK is find or long)
Reads the newest log in .harness/logs, so run it from the myharness folder right after a run.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from prepare import RULES, project_files

MAX_OPENED_FOR_FIND = 8

# Run inside the workspace; prints one line per failed item.
FIND_CHECK = """
from shop.shipping import shipping_for
for amount, expected in [(499.99, 40.0), (500.0, 0.0), (500.01, 0.0)]:
    if shipping_for(amount) != expected:
        print(f'shipping_for({amount})')
"""

LONG_CHECK = """
import importlib
for name, expression in RULES:
    apply = importlib.import_module('shop.rules.' + name).apply
    for amount in (19.99, 123.45, 1000.33):
        if apply(amount) != round(eval(expression, {'amount': amount}), 2):
            print(name)
            break
"""


def failures(workspace: Path, task: str) -> list[str]:
    code = FIND_CHECK
    if task == "long":
        code = f"RULES = {[(name, expr) for name, _, expr in RULES]!r}\n{LONG_CHECK}"
    done = subprocess.run(
        [sys.executable, "-B", "-c", code], cwd=workspace,
        capture_output=True, text=True, timeout=60, check=False,
    )
    if done.returncode != 0:
        return [f"the check could not run: {done.stderr.strip().splitlines()[-1]}"]
    return done.stdout.split()


def log_facts(log: Path) -> dict:
    events = [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines() if line]
    responses = [e for e in events if e["type"] == "model_response"]
    opened = {
        e["arguments"].get("path")
        for e in events
        if e["type"] == "tool_result" and e["tool"] in ("view_file", "read_file")
        and not e["result"].startswith("ERROR")
    }
    stop = next((e for e in reversed(events) if e["type"] == "stop"), None)
    return {
        "requests": len(responses),
        "tokens_in": sum(e["prompt_tokens"] for e in responses),
        "tokens_out": sum(e["completion_tokens"] for e in responses),
        "largest_request": max((e["prompt_tokens"] for e in responses), default=0),
        "compactions": sum(e["type"] == "compaction" for e in events),
        "files_opened": len(opened),
        "stopped": stop["reason"] if stop else "unfinished",
    }


def main() -> int:
    if len(sys.argv) != 3 or sys.argv[2] not in ("find", "long"):
        print("Usage: python bench/context/check.py WORKSPACE find|long")
        return 2
    workspace, task = Path(sys.argv[1]), sys.argv[2]
    logs = sorted(Path(".harness/logs").glob("*.jsonl"))
    if not workspace.is_dir() or not logs:
        print("FAIL  workspace or log not found (run this from the myharness folder)")
        return 1
    facts = log_facts(logs[-1])
    for key, value in {"log": logs[-1].name, **facts}.items():
        print(f"{key}: {value}")
    bad = failures(workspace, task)
    results = [("the work is correct", not bad, ", ".join(bad) or "all good")]
    if task == "find":
        total = len(project_files())
        results.append((
            "only part of the project was opened",
            facts["files_opened"] <= MAX_OPENED_FOR_FIND,
            f"{facts['files_opened']} of {total} files",
        ))
    for name, ok, detail in results:
        print(f"{'PASS' if ok else 'FAIL'}  {name}  ({detail})")
    return 0 if all(ok for _, ok, _ in results) else 1


if __name__ == "__main__":
    sys.exit(main())
