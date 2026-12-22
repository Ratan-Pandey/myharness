from __future__ import annotations

import os
import re
import subprocess
from pathlib import Path, PurePosixPath

from harness.tools.registry import Tool

MAX_READ_CHARS = 20_000
MAX_OUTPUT_CHARS = 4_000
COMMAND_TIMEOUT_S = 60


SECRET_NAME = re.compile(r"KEY|TOKEN|SECRET|PASSWORD|CREDENTIAL", re.IGNORECASE)


def safe_env() -> dict[str, str]:
    """The environment for commands, without API keys and other secrets."""
    return {k: v for k, v in os.environ.items() if not SECRET_NAME.search(k)}


def clean_path(root: Path, relative: str) -> str:
    """Drop a leading 'workspace/' that some models invent, unless that folder really exists."""
    parts = PurePosixPath(relative.replace("\\", "/")).parts
    if parts and parts[0] == "workspace" and not (root / "workspace").exists():
        return PurePosixPath(*parts[1:]).as_posix()
    return relative


def resolve_in_workspace(workspace: Path, relative: str) -> Path:
    root = workspace.resolve()
    relative = clean_path(root, relative)
    path = (root / relative).resolve()
    if not path.is_relative_to(root):
        raise ValueError(f"path '{relative}' is outside the workspace")
    return path


def _trim(text: str) -> str:
    if len(text) <= MAX_OUTPUT_CHARS:
        return text
    half = MAX_OUTPUT_CHARS // 2
    return text[:half] + "\n...[output trimmed]...\n" + text[-half:]


def make_basic_tools(workspace: Path) -> list[Tool]:
    def read_file(path: str) -> str:
        p = resolve_in_workspace(workspace, path)
        if not p.is_file():
            return f"ERROR: file '{path}' does not exist. Use run_command with 'dir' or 'ls' to look around."
        text = p.read_text(encoding="utf-8", errors="replace")
        if len(text) > MAX_READ_CHARS:
            return text[:MAX_READ_CHARS] + "\n...[file truncated]..."
        return text

    def write_file(path: str, content: str) -> str:
        p = resolve_in_workspace(workspace, path)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8", newline="\n")
        return f"wrote {len(content)} characters to {path}"

    def run_command(command: str) -> str:
        try:
            done = subprocess.run(
                command,
                shell=True,
                env=safe_env(),
                cwd=workspace.resolve(),
                capture_output=True,
                text=True,
                timeout=COMMAND_TIMEOUT_S,
                encoding="utf-8",
                errors="replace",
                check=False,
            )
        except subprocess.TimeoutExpired:
            return f"ERROR: command timed out after {COMMAND_TIMEOUT_S} seconds"
        output = _trim((done.stdout or "") + (done.stderr or ""))
        return f"exit code {done.returncode}\n{output}"

    return [
        Tool(
            name="read_file",
            description="Read a text file. The path is relative to the project folder.",
            parameters={
                "type": "object",
                "properties": {"path": {"type": "string"}},
                "required": ["path"],
            },
            risk="read",
            handler=read_file,
        ),
        Tool(
            name="write_file",
            description="Create or overwrite a file with the given full content.",
            parameters={
                "type": "object",
                "properties": {"path": {"type": "string"}, "content": {"type": "string"}},
                "required": ["path", "content"],
            },
            risk="write",
            handler=write_file,
        ),
        Tool(
            name="run_command",
            description="Run a shell command in the project folder and return its exit code and output.",
            parameters={
                "type": "object",
                "properties": {"command": {"type": "string"}},
                "required": ["command"],
            },
            risk="exec",
            handler=run_command,
        ),
    ]