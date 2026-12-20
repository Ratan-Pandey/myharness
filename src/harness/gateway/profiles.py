from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path

DEFAULT_PATH = Path(".harness") / "profiles.json"


@dataclass
class ModelProfile:
    name: str
    provider: str  # "ollama" or "openai_compat"
    native_tools: bool | None = None  # None means "not tested yet"
    edit_format: str = "search_replace"
    context_window: int | None = None
    max_output: int = 2048
    temperature: float = 0.2
    gen_tps: float | None = None  # generation speed, tokens per second
    prompt_tps: float | None = None  # prompt-reading speed, tokens per second
    tested_prompt_tokens: int | None = None  # size of the prompt used for prompt_tps
    notes: str = ""


def load_profiles(path: Path = DEFAULT_PATH) -> dict[str, ModelProfile]:
    if not path.exists():
        return {}
    raw = json.loads(path.read_text(encoding="utf-8"))
    return {name: ModelProfile(**fields) for name, fields in raw.items()}


def save_profile(profile: ModelProfile, path: Path = DEFAULT_PATH) -> None:
    profiles = load_profiles(path)
    profiles[profile.name] = profile
    path.parent.mkdir(parents=True, exist_ok=True)
    data = {name: asdict(p) for name, p in profiles.items()}
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")