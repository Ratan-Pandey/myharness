from harness.events.log import EventLog
from harness.gateway.base import FakeClient, Message, ModelResponse, ToolCall, Usage
from harness.loop.agent import build_system_prompt, run_agent
from harness.tools.files import make_v2_tools
from harness.tools.registry import ToolRegistry


def registry(path, **kwargs):
    (path / "inventory").mkdir(exist_ok=True)
    (path / "inventory" / "pricing.py").write_text("x = 1\n", encoding="utf-8")
    return ToolRegistry(make_v2_tools(path, **kwargs))


def reply(content="", calls=None):
    message = Message(role="assistant", content=content, tool_calls=calls or [])
    return ModelResponse(message=message, usage=Usage(10, 5), latency_s=0.1)


def test_wrong_folder_gets_the_real_path(tmp_path):
    result = registry(tmp_path).run("view_file", {"path": "src/inventory/pricing.py"})
    assert "Did you mean: inventory/pricing.py?" in result


def test_unknown_name_gets_the_file_list(tmp_path):
    result = registry(tmp_path).run("view_file", {"path": "src/inventory.py"})
    assert "Files in the project: inventory/pricing.py" in result


def test_hints_can_be_switched_off(tmp_path):
    result = registry(tmp_path, hints=False).run("view_file", {"path": "src/inventory.py"})
    assert "pricing" not in result and "list_files" in result


def test_done_after_a_failed_edit_is_questioned(tmp_path):
    edit = ToolCall(id="1", name="edit_file",
                    arguments={"path": "no.py", "old_text": "a", "new_text": "b"})
    script = [reply(calls=[edit]), reply("Fixed it."), reply("I could not apply it.")]
    result = run_agent(FakeClient(script), "t", registry(tmp_path), EventLog(tmp_path / "s.jsonl"))
    assert result.steps == 3 and result.final_text == "I could not apply it."


def test_system_prompt_has_no_example_folder():
    assert "src/" not in build_system_prompt({"view_file"})
