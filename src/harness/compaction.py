"""Keep the history that is sent to the model inside a token budget.

All history is resent at every step, so it grows until a request is too big.
Two stages, oldest steps first, and the newest steps are never touched:
1. shorten long tool results and long tool arguments,
2. if that is not enough, replace whole steps with one line each.
A budget too small to work in is raised: an agent that cannot remember a few files
reads them again and again and never finishes.
The event log still holds everything.
"""

from __future__ import annotations

import json
import re
from dataclasses import replace

from harness.gateway.base import Message, ToolCall

MARK = "[harness-compacted"
CHARS_PER_TOKEN = 4  # an estimate; the real count depends on the model
KEEP_STEPS = 2  # the newest steps stay word for word
TARGET = 0.7  # cut well below the budget, so the start of the history changes rarely
LONG_TEXT = 400
MIN_HISTORY = 1500  # tokens of history always left, whatever the budget says
MAX_HISTORY_LINES = 30
DETAIL_CHARS = 600  # how much of a listing or search result a summary line keeps
SUMMARY_TITLE = (
    f"{MARK}] Your own earlier steps, shortened to save space. They already happened, "
    "so do not repeat them."
)


def estimate_tokens(messages: list[Message]) -> int:
    chars = 0
    for m in messages:
        chars += len(m.content)
        chars += sum(len(c.name) + len(json.dumps(c.arguments, default=str)) for c in m.tool_calls)
    return chars // CHARS_PER_TOKEN


def _short_result(text: str) -> str:
    """Keep what tells the model how it went: the first line, and for commands the end."""
    lines = text.strip().splitlines() or [""]
    kept = [lines[0][:160]]
    if lines[0].startswith("exit code"):
        kept += [line[:160] for line in lines[1:][-2:]]
    kept.append(f"{MARK}: {len(text)} characters removed. Run the tool again if you need them.]")
    return "\n".join(kept)


def _short_call(call: ToolCall) -> ToolCall:
    arguments = {
        key: f"{MARK}: {len(value)} characters]"
        if isinstance(value, str) and len(value) > LONG_TEXT
        else value
        for key, value in call.arguments.items()
    }
    return replace(call, arguments=arguments)


def _shorten(message: Message) -> Message:
    """A shorter copy. The original object is not changed."""
    content = message.content
    if len(content) > LONG_TEXT:
        if message.role == "tool":
            content = _short_result(content)
        elif message.role == "assistant":
            content = f"{content[:200]} {MARK}]"
    return replace(message, content=content,
                   tool_calls=[_short_call(c) for c in message.tool_calls])


def _steps(messages: list[Message]) -> list[list[Message]]:
    """One group per model reply, with the results and reminders that followed it.
    A tool result must never be separated from its call, so groups are dropped whole."""
    groups: list[list[Message]] = []
    for message in messages:
        if message.role == "assistant" or not groups:
            groups.append([])
        groups[-1].append(message)
    return groups


def _new_line(arguments: dict) -> str:
    """The first line an edit added, so the summary says what was changed, not only where."""
    old = {line.strip() for line in str(arguments.get("old_text", "")).splitlines()}
    for line in str(arguments.get("new_text", "")).splitlines():
        if line.strip() and line.strip() not in old and not line.startswith(MARK):
            return line.strip()[:80]
    return ""


def _names(items: list[str]) -> str:
    text = ", ".join(items)
    if len(text) <= DETAIL_CHARS:
        return text
    kept = text[:DETAIL_CHARS].rsplit(", ", 1)[0]
    return f"{kept}, and {len(items) - kept.count(', ') - 1} more"


def _found(name: str, result: str) -> str:
    """What a listing or a search showed. Without it the model runs them again and again."""
    lines = result.strip().splitlines()
    if name == "list_files":
        return _names(lines)
    matches = [m for line in lines if (m := re.match(r"(.+?):\d+: ", line))]
    if not matches:
        return lines[0][:80] if lines else "ok"
    files = list(dict.fromkeys(m.group(1) for m in matches))
    return f"{len(matches)} matches in {_names(files)}"


class Compactor:
    def __init__(
        self, budget_tokens: int, keep_steps: int = KEEP_STEPS, min_history: int = MIN_HISTORY
    ) -> None:
        self.budget = budget_tokens
        self.keep = keep_steps
        self.min_history = min_history
        self._lines: dict[str, str] = {}  # one line per removed call; a repeat replaces it
        self._changed: dict[str, None] = {}  # files written, in order, without duplicates

    def _remember(self, group: list[Message]) -> None:
        calls = {c.id: c for m in group for c in m.tool_calls}
        for message in group:
            call = calls.get(message.tool_call_id or "")
            if message.role != "tool" or call is None:
                continue
            args = call.arguments
            what = str(args.get("path") or args.get("pattern") or args.get("command") or "")
            if call.name == "search":
                what = f"{args.get('pattern', '')!r} in {args.get('path') or '.'}"
            first = (message.content.strip().splitlines() or [""])[0]
            failed = first.startswith("ERROR")
            outcome = first[:80] if failed or first.startswith("exit code") else "ok"
            if call.name in ("list_files", "search") and not failed:
                outcome = _found(call.name, message.content)
            line = f"- {call.name} {what[:80]}: {outcome}"
            if first.startswith(("edited ", "wrote ")):
                self._changed[str(args.get("path", ""))] = None
                added = _new_line(args)
                if added:
                    line += f", it now has: {added}"
            key = f"{call.name} {json.dumps(args, sort_keys=True, default=str)}"
            self._lines.pop(key, None)  # so that the newest is listed last
            self._lines[key] = line

    def _summary(self) -> list[Message]:
        if not self._lines:
            return []
        parts = [SUMMARY_TITLE]
        older = len(self._lines) - MAX_HISTORY_LINES
        if older > 0:
            parts.append(f"({older} even earlier tool calls not listed)")
        parts += list(self._lines.values())[-MAX_HISTORY_LINES:]
        if self._changed:
            parts.append("Files you have changed so far: " + ", ".join(self._changed))
        parts.append(
            "If the change the task asks for is already made and the tests passed after it, "
            "reply with a short summary and call no tool."
        )
        return [Message(role="user", content="\n".join(parts))]

    def fit(self, messages: list[Message], overhead_tokens: int = 0) -> list[Message]:
        """The history to send. Returns the same list if nothing had to change.

        The first two messages (system prompt and task) are always kept.
        """
        if not self.budget:
            return messages
        head, body = messages[:2], messages[2:]
        # The rules, the task, the map and the tool definitions are sent every time.
        fixed = estimate_tokens(head) + overhead_tokens
        limit = max(self.budget, fixed + self.min_history * 3 // 2)
        if estimate_tokens(messages) + overhead_tokens <= limit:
            return messages
        if self._lines and body and body[0].content.startswith(MARK):
            body = body[1:]  # the old summary is rebuilt below
        groups = _steps(body)
        split = max(len(groups) - self.keep, 0)
        old = [[_shorten(m) for m in group] for group in groups[:split]]
        recent = [m for group in groups[split:] for m in group]

        def build() -> list[Message]:
            return [*head, *self._summary(), *(m for g in old for m in g), *recent]

        target = max(int(self.budget * TARGET), fixed + self.min_history) - overhead_tokens
        while old and estimate_tokens(build()) > target:
            self._remember(old.pop(0))
        return build()
