from __future__ import annotations

from harness.gateway.base import ModelClient
from harness.gateway.ollama import OllamaClient
from harness.gateway.openai_compat import OpenAICompatClient


def make_client(model: str, base_url: str = "", key_env: str = "") -> tuple[ModelClient, str]:
    """Return (client, provider name). Uses Ollama unless a base URL is given."""
    if base_url:
        if not key_env:
            raise ValueError("--key-env is required with --base-url")
        return OpenAICompatClient(model, base_url, key_env), "openai_compat"
    return OllamaClient(model), "ollama"