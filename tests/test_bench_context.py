import importlib.util
import json
from pathlib import Path

BENCH = Path(__file__).resolve().parents[1] / "bench" / "context"


def load(name):
    spec = importlib.util.spec_from_file_location(f"context_{name}", BENCH / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_the_seed_project_has_the_planted_problems(tmp_path):
    prepare, check = load("prepare"), load("check")
    prepare.create(tmp_path)
    assert len(prepare.project_files()) >= 30
    assert check.failures(tmp_path, "find") == ["shipping_for(500.0)"]
    assert len(check.failures(tmp_path, "long")) >= len(prepare.RULES) - 1


def test_a_correct_fix_passes(tmp_path):
    prepare, check = load("prepare"), load("check")
    prepare.create(tmp_path)
    shipping = tmp_path / "shop" / "shipping.py"
    shipping.write_text(shipping.read_text().replace("> FREE_FROM", ">= FREE_FROM"))
    for name, _, expression in prepare.RULES:
        module = tmp_path / "shop" / "rules" / f"{name}.py"
        module.write_text(
            module.read_text().replace(f"return {expression}", f"return round_money({expression})")
        )
    assert check.failures(tmp_path, "find") == []
    assert check.failures(tmp_path, "long") == []


def test_the_prompts_can_be_passed_on_a_powershell_command_line():
    for name in ("find", "long"):
        assert '"' not in (BENCH / f"{name}.txt").read_text(encoding="utf-8")


def test_log_facts_count_distinct_opened_files(tmp_path):
    view = {"type": "tool_result", "tool": "view_file", "arguments": {"path": "a.py"},
            "result": "ok"}
    events = [view, view, {"type": "model_response", "prompt_tokens": 7, "completion_tokens": 2}]
    log = tmp_path / "s.jsonl"
    log.write_text("\n".join(json.dumps(e) for e in events), encoding="utf-8")
    facts = load("check").log_facts(log)
    assert facts["files_opened"] == 1 and facts["tokens_in"] == 7 and facts["requests"] == 1
