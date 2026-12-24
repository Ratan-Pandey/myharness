"""Phase 3 tools: compact listing, capped search, windowed view and syntax-checked edits."""

from __future__ import annotations

import re
from collections.abc import Callable, Iterator
from pathlib import Path, PurePosixPath

from harness.tools.basic import clean_path, make_basic_tools, resolve_in_workspace
from harness.tools.diff import Change, newline_of
from harness.tools.registry import Tool

SKIP_DIRS = {
    ".git", ".harness", ".venv", "__pycache__", ".pytest_cache", ".ruff_cache", "node_modules"
}
MAX_FILES = 200
MAX_MATCHES = 50
VIEW_LINES = 100


def _walk(root: Path) -> Iterator[Path]:
    for path in sorted(root.rglob("*")):
        if not path.is_file() or SKIP_DIRS.intersection(path.relative_to(root).parts):
            continue
        if path.resolve().is_relative_to(root):  # skip links that point outside the project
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


def make_v2_tools(workspace: Path, lint: bool = True, hints: bool = True,
                  hidden: Callable[[str], bool] | None = None) -> list[Tool]:
    root = workspace.resolve()

    def not_found(kind: str, path: str) -> str:
        """Say what is missing and, if hints are on, which real files the model may have meant."""
        message = f"ERROR: {kind} '{path}' does not exist."
        names = [p.relative_to(root).as_posix() for p in _walk(root)] if hints else []
        if not names:
            return f"{message} Use list_files to see the real file names."
        wanted = PurePosixPath(path.replace("\\", "/")).name
        same = [n for n in names if PurePosixPath(n).name == wanted]
        if same:
            return f"{message} Did you mean: {', '.join(same[:5])}?"
        more = ", ..." if len(names) > 20 else ""
        return f"{message} Files in the project: {', '.join(names[:20])}{more}"

    def files_under(path: str | None) -> list[Path] | None:
        """Project files at or below path. None means the path does not exist."""
        target = resolve_in_workspace(root, path or ".")
        if not target.exists():
            return None
        return [p for p in _walk(root) if p.resolve().is_relative_to(target)]

    def list_files(path: str = "") -> str:
        found = files_under(path)
        if found is None:
            return not_found("path", path)
        names = [p.relative_to(root).as_posix() for p in found]
        if not names:
            return "(no files here)"
        more = f"\n...and {len(names) - MAX_FILES} more files" if len(names) > MAX_FILES else ""
        return "\n".join(names[:MAX_FILES]) + more

    def search(pattern: str, path: str = "") -> str:
        found = files_under(path)
        if found is None:
            return not_found("path", path)
        try:
            regex = re.compile(pattern, re.IGNORECASE)
        except re.error:
            regex = re.compile(re.escape(pattern), re.IGNORECASE)
        matches: list[str] = []
        for file in found:
            if hidden and hidden(file.resolve().relative_to(root).as_posix()):
                continue
            try:
                text = file.read_text(encoding="utf-8")
            except (UnicodeDecodeError, OSError):
                continue
            for number, line in enumerate(text.splitlines(), 1):
                if regex.search(line):
                    if len(matches) == MAX_MATCHES:
                        return "\n".join(matches) + "\n...more than 50 matches. Use a narrower pattern."
                    matches.append(f"{file.relative_to(root).as_posix()}:{number}: {line.strip()[:160]}")
        return "\n".join(matches) or f"no matches for {pattern!r}"

    def view_file(path: str, start_line: int = 1) -> str:
        p = resolve_in_workspace(root, path)
        if not p.is_file():
            return not_found("file", path)
        lines = p.read_text(encoding="utf-8", errors="replace").splitlines()
        start = max(int(start_line), 1)
        window = lines[start - 1 : start - 1 + VIEW_LINES]
        header = f"{path} (lines {start}-{start + len(window) - 1} of {len(lines)})"
        body = "\n".join(f"{start + i:>4} | {line}" for i, line in enumerate(window))
        return f"{header}\n{body}"

    def plan_edit(path: str, old_text: str, new_text: str) -> Change | str:
        p = resolve_in_workspace(root, path)
        if not p.is_file():
            return not_found("file", path)
        content = p.read_text(encoding="utf-8")
        old_text, new_text = (t.replace("\r\n", "\n") for t in (old_text, new_text))
        count = content.count(old_text) if old_text else 0
        if count == 0:
            return "ERROR: old_text was not found. View the file again and copy the exact lines, without line numbers."
        if count > 1:
            return f"ERROR: old_text matches {count} places. Include more surrounding lines so it matches once."
        updated = content.replace(old_text, new_text)
        problem = _syntax_error(path, updated) if lint else None
        if problem:
            return f"ERROR: edit rejected, the file is unchanged. It would cause a syntax error at {problem}"
        return Change(clean_path(root, path), p, content, updated, newline_of(p))

    def edit_file(path: str, old_text: str, new_text: str) -> str:
        change = plan_edit(path, old_text, new_text)
        if isinstance(change, str):
            return change
        change.apply()
        return f"edited {change.name}"

    def plan_write(path: str, content: str) -> Change | str:
        p = resolve_in_workspace(root, path)
        problem = _syntax_error(path, content) if lint else None
        if problem:
            return f"ERROR: file not written. It has a syntax error at {problem}. Send plain code, not a diff."
        before = p.read_text(encoding="utf-8", errors="replace") if p.is_file() else None
        content = content.replace("\r\n", "\n")
        return Change(clean_path(root, path), p, before, content, newline_of(p))

    def write_file(path: str, content: str) -> str:
        change = plan_write(path, content)
        if isinstance(change, str):
            return change
        change.apply()
        return f"wrote {len(change.after)} characters to {change.name}"

    def tool(name, description, props, required, risk, handler, plan=None) -> Tool:
        parameters = {"type": "object", "properties": props, "required": required}
        return Tool(name, description, parameters, risk, handler, plan)

    text = {"type": "string"}
    run_command = next(t for t in make_basic_tools(root) if t.name == "run_command")
    return [
        tool("list_files", "List the project files. Optional path limits it to one folder.",
             {"path": text}, [], "read", list_files),
        tool("search", "Search files for a regular expression. Returns path:line: text. "
             "Optional path limits it to one file or folder.",
             {"pattern": text, "path": text}, ["pattern"], "read", search),
        tool("view_file", "Show up to 100 numbered lines of a file, starting at start_line.",
             {"path": text, "start_line": {"type": "integer"}}, ["path"], "read", view_file),
        tool("edit_file", "Replace old_text (must match exactly once) with new_text in an existing file.",
             {"path": text, "old_text": text, "new_text": text},
             ["path", "old_text", "new_text"], "write", edit_file, plan_edit),
        tool("write_file", "Create a new file, or replace a whole file, with the given content.",
             {"path": text, "content": text}, ["path", "content"], "write", write_file, plan_write),
        run_command,
    ]
