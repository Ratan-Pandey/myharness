"""Decide whether a tool call is allowed, needs approval, or is denied."""

from __future__ import annotations

import re
from dataclasses import dataclass
from fnmatch import fnmatchcase
from pathlib import Path
from typing import Any

import yaml

from harness.tools.basic import resolve_in_workspace

DEFAULT_RULES = Path(__file__).with_name("rules.yaml")
STRICTNESS = {"allow": 0, "ask": 1, "deny": 2}
RULE_KEYS = {"name", "action", "risks", "reason", "paths", "commands", "existing"}


@dataclass
class Decision:
    action: str  # "allow", "ask" or "deny"
    rule: str
    reason: str = ""


def _normalise(relative: str) -> str:
    """Lower case, without the trailing dots and spaces that Windows ignores in names."""
    return "/".join(part.rstrip(". ") or part for part in relative.split("/")).lower()


class Policy:
    def __init__(self, workspace: Path, rules_file: Path = DEFAULT_RULES) -> None:
        self.root = workspace.resolve()
        self.rules_file = rules_file.resolve()
        self.redact = True  # remove secrets from tool output
        self.write_only = ""  # if set, the only folder that may be written to, ending in "/"
        data = yaml.safe_load(rules_file.read_text(encoding="utf-8"))
        self.defaults: dict[str, str] = data["defaults"]
        self.rules: list[dict[str, Any]] = data["rules"]
        # A typo must stop the program, not silently switch a rule off.
        for rule in self.rules:
            unknown = set(rule) - RULE_KEYS
            if unknown or rule.get("action") not in STRICTNESS or not rule.get("risks"):
                raise ValueError(f"bad policy rule {rule.get('name', '?')!r} {sorted(unknown)}")
        if any(action not in STRICTNESS for action in self.defaults.values()):
            raise ValueError("bad policy default: use allow, ask or deny")

    @staticmethod
    def _path_matches(rule: dict[str, Any], relative: str) -> bool:
        name = relative.rsplit("/", 1)[-1]
        return any(
            fnmatchcase(relative, p.lower()) or ("/" not in p and fnmatchcase(name, p.lower()))
            for p in rule.get("paths", [])
        )

    def unreadable(self, relative: str) -> bool:
        """True if a read of this file is denied. Used to keep it out of search results."""
        relative = _normalise(relative)
        return any(
            r["action"] == "deny" and "read" in r["risks"] and self._path_matches(r, relative)
            for r in self.rules
        )

    def check(self, risk: str, arguments: dict[str, Any]) -> Decision:
        relative, exists = "", False
        path = arguments.get("path")
        if path:
            try:
                target = resolve_in_workspace(self.root, str(path))
            except (ValueError, OSError):
                return Decision("deny", "workspace-guard", "the path is outside the project folder")
            relative = _normalise(target.relative_to(self.root).as_posix())
            exists = target.exists()
            if risk == "write" and target == self.rules_file:
                return Decision("deny", "rules-file", "the agent may not change its own rules")
            if ":" in relative:
                return Decision("deny", "workspace-guard", "':' is not allowed in a file name")

        if risk == "write" and self.write_only and not relative.startswith(self.write_only):
            return Decision("deny", "reproduce-first",
                            f"in the reproduction step only {self.write_only} may be written")

        command = str(arguments.get("command", ""))
        matched: list[Decision] = []
        for rule in self.rules:
            if risk not in rule["risks"] or (rule.get("existing") and not exists):
                continue
            hit = bool(relative) and self._path_matches(rule, relative)
            hit = hit or any(re.search(p, command, re.IGNORECASE) for p in rule.get("commands", []))
            if hit:
                matched.append(Decision(rule["action"], rule["name"], rule.get("reason", "")))
        if matched:
            return max(matched, key=lambda d: STRICTNESS[d.action])
        return Decision(self.defaults.get(risk, "ask"), "default")
