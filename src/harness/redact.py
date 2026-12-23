"""Remove secrets from tool output before the model or the log sees it."""

from __future__ import annotations

import os
import re

from harness.tools.basic import SECRET_NAME

MARK = "[REDACTED"

PATTERNS = {
    "private-key": r"-----BEGIN [A-Z ]*PRIVATE KEY-----[\s\S]*?(-----END [A-Z ]*PRIVATE KEY-----|\Z)",
    "groq-key": r"\bgsk_[A-Za-z0-9]{20,}",
    "google-key": r"\bAIza[0-9A-Za-z_\-]{30,}",
    "api-key": r"\bsk-[A-Za-z0-9_\-]{20,}",
    "github-token": r"\b(gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,})",
    "aws-key": r"\bAKIA[0-9A-Z]{16}\b",
}
# NAME=value lines as in .env files, and quoted values assigned to secret-looking names.
ENV_LINE = re.compile(r"(?m)\b([A-Z0-9_]*(?:KEY|TOKEN|SECRET|PASSWORD)[A-Z0-9_]*=)[^\s'\"()\[\]]{12,}")
QUOTED = re.compile(
    r"(?i)((?:api_?key|token|secret|password)\w*[\"']?\s*[:=]\s*[\"'])[^\"'\s]{12,}(?=[\"'])"
)


def redact(text: str) -> str:
    # exact values of this machine's own secret variables, whatever they look like
    for name, value in os.environ.items():
        if SECRET_NAME.search(name) and len(value) >= 12:
            text = text.replace(value, f"{MARK}:{name}]")
    for label, pattern in PATTERNS.items():
        text = re.sub(pattern, f"{MARK}:{label}]", text)
    text = ENV_LINE.sub(rf"\1{MARK}:value]", text)
    return QUOTED.sub(rf"\1{MARK}:value]", text)
