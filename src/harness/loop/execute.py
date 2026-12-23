"""Run one tool call: validate it, apply the policy, ask the user if needed."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from harness.checkpoints import CheckpointError, Checkpoints
from harness.gateway.base import ToolCall
from harness.policy.engine import Decision, Policy
from harness.redact import MARK, redact
from harness.tools.registry import ToolRegistry

Approver = Callable[[str, dict[str, Any]], bool]


@dataclass
class Outcome:
    result: str
    approved: bool | None  # None: the call was malformed, nobody was asked
    rule: str = ""


def execute_call(
    call: ToolCall,
    registry: ToolRegistry,
    policy: Policy | None,
    approve: Approver | None,
    checkpoints: Checkpoints | None = None,
) -> Outcome:
    outcome = _execute(call, registry, policy, approve, checkpoints)
    if policy is None or policy.redact:
        outcome.result = redact(outcome.result)
    return outcome


def _execute(
    call: ToolCall,
    registry: ToolRegistry,
    policy: Policy | None,
    approve: Approver | None,
    checkpoints: Checkpoints | None,
) -> Outcome:
    error = registry.validate(call.name, call.arguments)
    if error:
        return Outcome(error, None)
    risk = registry.get(call.name).risk
    if policy is not None:
        decision = policy.check(risk, call.arguments)
    else:
        decision = Decision("ask" if risk == "exec" and approve else "allow", "no-policy")

    written = f"{call.arguments.get('content', '')}{call.arguments.get('new_text', '')}"
    if risk == "write" and MARK in written:
        return Outcome(
            "ERROR: the text contains a [REDACTED] marker, which would overwrite the real value. "
            "Edit around that line instead.",
            False,
            "redaction-marker",
        )
    if decision.action == "deny":
        return Outcome(
            f"ERROR: blocked by policy rule '{decision.rule}': {decision.reason}. "
            "Do not retry it; choose another approach.",
            False,
            decision.rule,
        )
    if decision.action == "ask":
        planned = registry.plan(call.name, call.arguments)
        if isinstance(planned, str):  # it would fail anyway, so do not ask
            return Outcome(planned, None, decision.rule)
        # If approval is needed and nobody can give it, the answer is no.
        if not (approve and approve(call.name, call.arguments)):
            return Outcome(
                "The user denied this action. Do not retry it; choose another approach.",
                False,
                decision.rule,
            )
        if registry.plan(call.name, call.arguments) != planned:
            return Outcome(
                "ERROR: the file changed while waiting for approval. Nothing was written. "
                "View it again.",
                None,
                decision.rule,
            )
    if checkpoints is not None and risk in ("write", "exec"):
        what = call.arguments.get("path") or call.arguments.get("command") or ""
        try:
            checkpoints.save(f"before {call.name}: {what}".replace("\n", " "))
        except CheckpointError as e:
            # Without a way back, do not change anything.
            return Outcome(f"ERROR: could not save a checkpoint, nothing was done. {e}", None)
    return Outcome(registry.run(call.name, call.arguments), True, decision.rule)
