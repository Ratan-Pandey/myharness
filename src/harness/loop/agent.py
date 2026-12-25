from __future__ import annotations

import json
import platform
import re
from collections.abc import Callable
from dataclasses import dataclass, replace

from harness.checkpoints import Checkpoints
from harness.compaction import CHARS_PER_TOKEN, Compactor, estimate_tokens
from harness.events.log import EventLog
from harness.gateway.base import Message, ModelClient, ToolCall
from harness.gateway.toolcall_fallback import extract_text_tool_calls
from harness.loop.execute import Approver, execute_call
from harness.loop.stop import (
    REPEAT_HINT,
    STALL_STOP,
    STALL_WARN_EVERY,
    RepeatTracker,
    StallTracker,
    call_failed,
)
from harness.policy.engine import Policy
from harness.tools.registry import ToolRegistry
from harness.verify import Report

SYSTEM_PROMPT = """You are a careful coding agent working inside a project folder.
Rules:
- Use the tools to do the work.
- File paths are relative to the project folder. Use paths exactly as the tools report them; never guess a path.
- Call tools through the tool-calling mechanism, never by writing JSON in your reply, and use the exact argument names from the tool definitions.
- Look at existing files before changing them.
- After writing code, run it with run_command to check that it works. If it fails, read the error and fix it.
- When you test your code, use exactly the inputs given in the task.
- Keep changes small and only do what the task asks.
- When the task is finished, reply with a short summary and do not call any tool.
- If you cannot finish, say exactly what is blocking you.
- Shell commands run on {os_name}; use commands that work there (for example dir on Windows, ls on Linux)."""


MAX_NUDGES = 2


def looks_failed(result: str) -> bool:
    """True if a run_command result looks like a failure (non-zero exit, traceback or an error message)."""
    first_line, _, body = result.partition("\n")
    match = re.match(r"exit code (-?\d+)", first_line)
    if match and match.group(1) != "0":
        return True
    return bool(re.search(r"Traceback \(most recent call last\)|\berror\b", body, re.IGNORECASE))


NOT_APPLIED_NUDGE = (
    "You showed code in your reply but no file has been changed. If the task needs a change, "
    "apply it with a tool and then run the tests or the program. If it does not, say why."
)

EDIT_FAILED_NUDGE = (
    "No file has been changed: your edit failed. A passing test run does not mean your change was "
    "applied. Read the error, look at the real file and apply the change, or say what blocks you."
)

EMPTY_REPLY_NUDGE = (
    "Your reply was empty, so the task is not finished. Continue with the next tool call. "
    "If you are done, say what you changed. If you cannot do it, say why."
)


def stall_nudge(changed: list[str]) -> str:
    done = ", ".join(changed) or "none"
    return (
        "You keep repeating calls you already made, and no file has changed since. "
        f"Files changed so far in this run: {done}. Do not list or search again. "
        "Pick one file that still needs the change, view it, and edit it in your next step. "
        "If nothing is left to change, reply with a short summary and call no tool."
    )


def strip_tool_prefix(calls: list[ToolCall], names: set[str]) -> list[ToolCall]:
    """Some models invent a prefix (gpt-oss writes repo_browser.view_file). Use the real tool."""
    fixed = []
    for call in calls:
        short = call.name.rsplit(".", 1)[-1]
        if call.name not in names and short in names:
            call = replace(call, name=short)
        fixed.append(call)
    return fixed


def build_system_prompt(tool_names: set[str], shell_os: str | None = None) -> str:
    """Add advice only about tools that are actually offered."""
    prompt = SYSTEM_PROMPT.format(os_name=shell_os or platform.system())
    explore = [name for name in ("list_files", "search", "view_file") if name in tool_names]
    if explore:
        prompt += (
            f"\n- Explore and read with {', '.join(explore)}. "
            "Do not use shell commands to list or read files."
        )
    if "edit_file" in tool_names:
        prompt += "\n- Change existing files with edit_file."
        if "write_file" in tool_names:
            prompt += " Use write_file only for new files."
    return prompt


@dataclass
class AgentResult:
    final_text: str
    stopped: str  # "done", "step_limit", "token_limit", "repeated_error",
    # "no_progress" or "verification_failed"
    steps: int
    prompt_tokens: int
    completion_tokens: int
    report: Report | None = None  # set when the harness verified the finished work


def run_agent(
    client: ModelClient,
    task: str,
    registry: ToolRegistry,
    log: EventLog,
    max_steps: int = 12,
    max_total_tokens: int = 60_000,
    approve: Approver | None = None,
    completion_gate: bool = True,
    max_repeats: int = 3,
    policy: Policy | None = None,
    checkpoints: Checkpoints | None = None,
    shell_os: str | None = None,
    verify: Callable[[], Report] | None = None,
    max_fixes: int = 3,
    context: str = "",  # what the harness knows about the project, such as the repo map
    context_tokens: int = 0,  # compact the history above this size; 0 switches it off
) -> AgentResult:
    messages = [
        Message(role="system", content=build_system_prompt(registry.names(), shell_os)),
        Message(role="user", content=f"{task}\n\n{context}" if context else task),
    ]
    log.emit("task", task=task, model=client.name, tools=sorted(registry.names()))
    prompt_total = 0
    completion_total = 0
    last_command_result: str | None = None
    nudges = 0
    files_changed = False
    asked_to_apply = False
    write_failed = False
    repeats = RepeatTracker(max_repeats)
    stall = StallTracker()
    warned = 0  # stall warnings sent since the last file change
    changed: dict[str, None] = {}  # files written in this run, in order
    stuck = False
    fixes = 0
    asked_to_continue = False

    compactor = Compactor(context_tokens)
    tool_tokens = len(json.dumps(registry.schemas())) // CHARS_PER_TOKEN

    for step in range(1, max_steps + 1):
        fitted = compactor.fit(messages, tool_tokens)
        if fitted is not messages:
            before = estimate_tokens(messages) + tool_tokens
            after = estimate_tokens(fitted) + tool_tokens
            if after < before:
                log.emit("compaction", step=step, before=before, after=after)
            messages = fitted
        resp = client.chat(messages, tools=registry.schemas())
        prompt_total += resp.usage.prompt_tokens
        completion_total += resp.usage.completion_tokens
        msg = resp.message
        if not msg.tool_calls:
            found = extract_text_tool_calls(msg.content, registry.names())
            if found:
                msg = Message(role="assistant", content=msg.content, tool_calls=found)
                log.emit("fallback_tool_call", step=step, count=len(found))
        msg.tool_calls = strip_tool_prefix(msg.tool_calls, registry.names())
        log.emit(
            "model_response",
            step=step,
            content=msg.content,
            tool_calls=[{"name": c.name, "arguments": c.arguments} for c in msg.tool_calls],
            prompt_tokens=resp.usage.prompt_tokens,
            completion_tokens=resp.usage.completion_tokens,
            latency_s=round(resp.latency_s, 2),
        )
        messages.append(msg)

        if not msg.tool_calls:
            if completion_gate and not msg.content.strip() and not asked_to_continue:
                asked_to_continue = True
                log.emit("nudge", step=step, count=1, reason="empty_reply")
                messages.append(Message(role="user", content=EMPTY_REPLY_NUDGE))
                continue
            unapplied = write_failed or "```" in msg.content
            if completion_gate and not files_changed and not asked_to_apply and unapplied:
                asked_to_apply = True
                reason = "edit_failed" if write_failed else "code_not_applied"
                log.emit("nudge", step=step, count=1, reason=reason)
                nudge = EDIT_FAILED_NUDGE if write_failed else NOT_APPLIED_NUDGE
                messages.append(Message(role="user", content=nudge))
                continue
            if (
                completion_gate
                and last_command_result is not None
                and nudges < MAX_NUDGES
                and looks_failed(last_command_result)
            ):
                nudges += 1
                log.emit("nudge", step=step, count=nudges)
                messages.append(
                    Message(
                        role="user",
                        content=(
                            "Your last command output looks like a failure:\n"
                            f"{last_command_result[:500]}\n"
                            "If this is a bug in your code, fix it and run it again with the inputs "
                            "from the task. If it is not a failure, explain why."
                        ),
                    )
                )
                continue
            report = verify() if verify else None
            stopped = "done"
            if report:
                log.emit("verification", step=step, status=report.status,
                         checks={c.name: c.status for c in report.checks})
                if report.failed:
                    if fixes < max_fixes:
                        fixes += 1
                        messages.append(Message(role="user", content=report.feedback()))
                        continue
                    stopped = "verification_failed"
            log.emit("stop", reason=stopped, steps=step)
            return AgentResult(
                msg.content, stopped, step, prompt_total, completion_total, report
            )

        for call in msg.tool_calls:
            tool = registry.get(call.name)
            outcome = execute_call(call, registry, policy, approve, checkpoints)
            result, approved = outcome.result, outcome.approved
            if approved:
                if call.name == "run_command":
                    last_command_result = result
                if tool is not None and tool.risk == "write" and not result.startswith("ERROR"):
                    files_changed = True
                    repeats.reset()
                    stall.reset()
                    warned = 0
                    changed[str(call.arguments.get("path", ""))] = None
                elif tool is not None:
                    stall.record(call.name, call.arguments)
            failed = approved is False or call_failed(result)
            if failed and tool is not None and tool.risk == "write":
                write_failed = True
            seen = repeats.record(call.name, call.arguments, failed)
            if seen > 1:
                result += REPEAT_HINT
                stuck = stuck or seen >= max_repeats
            log.emit(
                "tool_result",
                step=step,
                tool=call.name,
                arguments=call.arguments,
                approved=approved,
                rule=outcome.rule,
                result=result[:2000],
            )
            messages.append(Message(role="tool", content=result, tool_call_id=call.id))

        if stuck:
            log.emit("stop", reason="repeated_error", steps=step)
            return AgentResult("", "repeated_error", step, prompt_total, completion_total)

        if stall.repeats >= STALL_STOP:
            log.emit("stop", reason="no_progress", steps=step)
            return AgentResult("", "no_progress", step, prompt_total, completion_total)
        if stall.repeats >= (warned + 1) * STALL_WARN_EVERY:
            warned += 1
            log.emit("nudge", step=step, count=warned, reason="no_progress")
            messages.append(Message(role="user", content=stall_nudge(list(changed))))

        if prompt_total + completion_total >= max_total_tokens:
            log.emit("stop", reason="token_limit", steps=step)
            return AgentResult("", "token_limit", step, prompt_total, completion_total)

    log.emit("stop", reason="step_limit", steps=max_steps)
    return AgentResult("", "step_limit", max_steps, prompt_total, completion_total)
