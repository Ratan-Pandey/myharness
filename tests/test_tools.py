import pytest

from harness.tools.basic import make_basic_tools, resolve_in_workspace
from harness.tools.registry import ToolRegistry


def registry(tmp_path):
    return ToolRegistry(make_basic_tools(tmp_path))


def test_write_then_read(tmp_path):
    reg = registry(tmp_path)
    assert "wrote" in reg.run("write_file", {"path": "a/b.txt", "content": "hello"})
    assert reg.run("read_file", {"path": "a/b.txt"}) == "hello"


def test_path_escape_is_blocked(tmp_path):
    reg = registry(tmp_path)
    result = reg.run("read_file", {"path": "../secret.txt"})
    assert result.startswith("ERROR") and "outside the workspace" in result
    with pytest.raises(ValueError):
        resolve_in_workspace(tmp_path, "../x")


def test_run_command_returns_exit_code_and_output(tmp_path):
    result = registry(tmp_path).run("run_command", {"command": "echo hi"})
    assert result.startswith("exit code 0")
    assert "hi" in result


def test_unknown_tool_and_bad_arguments(tmp_path):
    reg = registry(tmp_path)
    assert "unknown tool" in reg.run("delete_everything", {})
    assert reg.run("read_file", {"wrong": 1}).startswith("ERROR: wrong arguments")
    assert "not valid JSON" in reg.run("read_file", {"__invalid_json__": "{x"})


def test_missing_file_message_helps(tmp_path):
    assert "does not exist" in registry(tmp_path).run("read_file", {"path": "nope.py"})




def test_wrong_argument_name_lists_expected_names(tmp_path):
    result = registry(tmp_path).run("run_command", {"cmd": "echo hi"})
    assert result.startswith("ERROR: wrong arguments for run_command")
    assert "unexpected: cmd" in result and "missing: command" in result
    assert "command (string)" in result




def test_write_file_keeps_exact_newlines(tmp_path):
    registry(tmp_path).run("write_file", {"path": "x.py", "content": "a\nb\n"})
    assert (tmp_path / "x.py").read_bytes() == b"a\nb\n"