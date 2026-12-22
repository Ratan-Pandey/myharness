"""Phase 3 tools: compact listing, capped search, windowed view and syntax-checked edits."""

from __future__ import annotations

import re
from collections.abc import Iterator
from pathlib import Path

from harness.tools.basic import make_basic_tools, resolve_in_workspace
from harness.tools.registry import Tool

SKIP_DIRS = {".git", ".venv", "__pycache__", ".pytest_cache", ".ruff_cache", "node_modules"}
MAX_FILES = 200
MAX_MATCHES = 50
VIEW_LINES = 100


def _walk(root: Path) -> Iterator[Path]:
    for path in sorted(root.rglob("*")):
        if path.is_file() and not SKIP_DIRS.intersection(path.relative_to(root).parts):
            yield path


def _syntax_error(path: str, content: str) -> str | None:
    if not path.endswith(".py"):
        return None
    try:
        compile(content, path, "exec")
    except SyntaxError as e:
        return f"line {e.lineno}: {e.msg}: {(e.text or '').strip()!r}"
    except ValueError as e:
        return str(e)
    return None


def make_v2_tools(workspace: Path, lint: bool = True) -> list[Tool]:
    root = workspace.resolve()

    def list_files() -> str:
        names = [p.relative_to(root).as_posix() for p in _walk(root)]
        if not names:
            return "(the workspace is empty)"
        more = f"\n...and {len(names) - MAX_FILES} more files" if len(names) > MAX_FILES else ""
        return "\n".join(names[:MAX_FILES]) + more

    def search(pattern: str) -> str:
        try:
            regex = re.compile(pattern, re.IGNORECASE)
        except re.error:
            regex = re.compile(re.escape(pattern), re.IGNORECASE)
        matches: list[str] = []
        for path in _walk(root):
            try:
                text = path.read_text(encoding="utf-8")
            except (UnicodeDecodeError, OSError):
                continue
            for number, line in enumerate(text.splitlines(), 1):
                if regex.search(line):
                    if len(matches) == MAX_MATCHES:
                        return "\n".join(matches) + "\n...more than 50 matches. Use a narrower pattern."
                    matches.append(f"{path.relative_to(root).as_posix()}:{number}: {line.strip()[:160]}")
        return "\n".join(matches) or f"no matches for {pattern!r}"

    def view_file(path: str, start_line: int = 1) -> str:
        p = resolve_in_workspace(root, path)
        if not p.is_file():
            return f"ERROR: file '{path}' does not exist. Use list_files to see the real file names."
        lines = p.read_text(encoding="utf-8", errors="replace").splitlines()
        start = max(int(start_line), 1)
        window = lines[start - 1 : start - 1 + VIEW_LINES]
        header = f"{path} (lines {start}-{start + len(window) - 1} of {len(lines)})"
        body = "\n".join(f"{start + i:>4} | {line}" for i, line in enumerate(window))
        return f"{header}\n{body}"

    def edit_file(path: str, old_text: str, new_text: str) -> str:
        p = resolve_in_workspace(root, path)
        if not p.is_file():
            return f"ERROR: file '{path}' does not exist. Use list_files to see the real file names."
        content = p.read_text(encoding="utf-8")
        count = content.count(old_text) if old_text else 0
        if count == 0:
            return "ERROR: old_text was not found. View the file again and copy the exact lines, without line numbers."
        if count > 1:
            return f"ERROR: old_text matches {count} places. Include more surrounding lines so it matches once."
        updated = content.replace(old_text, new_text)
        problem = _syntax_error(path, updated) if lint else None
        if problem:
            return f"ERROR: edit rejected, the file is unchanged. It would cause a syntax error at {problem}"
        p.write_text(updated, encoding="utf-8", newline="\n")
        return f"edited {path}"

    def write_file(path: str, content: str) -> str:
        p = resolve_in_workspace(root, path)
        problem = _syntax_error(path, content) if lint else None
        if problem:
            return f"ERROR: file not written. It has a syntax error at {problem}. Send plain code, not a diff."
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8", newline="\n")
        return f"wrote {len(content)} characters to {path}"

    def tool(name, description, props, required, risk, handler) -> Tool:
        parameters = {"type": "object", "properties": props, "required": required}
        return Tool(name, description, parameters, risk, handler)

    text = {"type": "string"}
    run_command = next(t for t in make_basic_tools(root) if t.name == "run_command")
    return [
        tool("list_files", "List every file in the workspace.", {}, [], "read", list_files),
        tool("search", "Search all files for a regular expression. Returns path:line: text.",
             {"pattern": text}, ["pattern"], "read", search),
        tool("view_file", "Show up to 100 numbered lines of a file, starting at start_line.",
             {"path": text, "start_line": {"type": "integer"}}, ["path"], "read", view_file),
        tool("edit_file", "Replace old_text (must match exactly once) with new_text in an existing file.",
             {"path": text, "old_text": text, "new_text": text},
             ["path", "old_text", "new_text"], "write", edit_file),
        tool("write_file", "Create a new file, or replace a whole file, with the given content.",
             {"path": text, "content": text}, ["path", "content"], "write", write_file),
        run_command,
    ]