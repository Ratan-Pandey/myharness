"""Run a shell command with a time limit, an output limit and clean-up of child processes."""

from __future__ import annotations

import os
import signal
import subprocess
import tempfile
import time
from pathlib import Path

MAX_OUTPUT_BYTES = 10_000_000


def _kill_tree(process: subprocess.Popen) -> None:
    """Kill the shell and everything it started. Killing only the shell leaves children running."""
    if os.name == "nt":
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(process.pid)],
                       capture_output=True, check=False)
    else:
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
    process.wait()


def run_limited(
    command: str | list[str], cwd: Path, env: dict[str, str], timeout_s: float, keep_chars: int
) -> tuple[int | None, str, str]:
    """Return (exit code, output, problem). The exit code is None if the command was killed."""
    half = keep_chars // 2
    with tempfile.TemporaryFile() as out:
        process = subprocess.Popen(
            command, shell=isinstance(command, str), cwd=cwd, env=env, stdin=subprocess.DEVNULL,
            stdout=out, stderr=subprocess.STDOUT, start_new_session=os.name != "nt",
        )
        problem = ""
        deadline = time.monotonic() + timeout_s
        try:
            while process.poll() is None:
                if time.monotonic() > deadline:
                    problem = f"command timed out after {timeout_s:g} seconds"
                elif os.fstat(out.fileno()).st_size > MAX_OUTPUT_BYTES:
                    problem = "command produced too much output"
                if problem:
                    break
                time.sleep(0.05)
        finally:
            if process.poll() is None:
                _kill_tree(process)
        size = os.fstat(out.fileno()).st_size
        out.seek(0)
        if size <= keep_chars:
            data = out.read()
        else:
            data = out.read(half)
            out.seek(size - half)
            data += b"\n...[output trimmed]...\n" + out.read()
    text = data.decode("utf-8", errors="replace").replace("\r\n", "\n")
    return (None if problem else process.returncode), text, problem
