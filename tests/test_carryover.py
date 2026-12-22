import os

import pytest
from typer.testing import CliRunner

from harness.cli import app
from harness.events.log import EventLog
from harness.gateway.base import FakeClient, Message, ModelResponse, ToolCall, Usage
from harness.loop.agent import build_system_prompt, run_agent
from harness.tools.files import make_v2_tools
from harness.tools.registry import ToolRegistry


def registry(path):
    return ToolRegistry(make_v2_tools(path))


def put(root, name, text):
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def reply(content="", calls=None):
    message = Message(role="assistant", content=content, tool_calls=calls or [])
    return ModelResponse(message=message, usage=Usage(10, 5), latency_s=0.1)


def call(name, **arguments):
    return ToolCall(id=f"id-{name}", name=name, arguments=arguments)


def run(tmp_path, script, **kwargs):
    log = EventLog(tmp_path / "s.jsonl")
    work = tmp_path / "work"
    work.mkdir(exist_ok=True)
    return run_agent(FakeClient(script), "t", registry(work), log, **kwargs)


@pytest.mark.parametrize("path", ["workspace/pkg/a.py", "workspace\\pkg\\a.py", "./workspace/pkg/a.py"])
def test_invented_workspace_prefix_is_removed(tmp_path, path):
    put(tmp_path, "pkg/a.py", "x = 1\n")
    assert "x = 1" in registry(tmp_path).run("view_file", {"path": path})


def test_real_workspace_folder_is_kept(tmp_path):
    put(tmp_path, "workspace/a.txt", "inside")
    assert "inside" in registry(tmp_path).run("view_file", {"path": "workspace/a.txt"})


def test_prefix_removal_cannot_escape(tmp_path):
    result = registry(tmp_path).run("view_file", {"path": "workspace/../../secret.txt"})
    assert "outside the workspace" in result


def test_list_and_search_accept_a_path(tmp_path):
    put(tmp_path, "pkg/a.py", "needle\n")
    put(tmp_path, "other/b.py", "needle\n")
    reg = registry(tmp_path)
    assert reg.run("list_files", {"path": "pkg"}) == "pkg/a.py"
    assert reg.run("search", {"pattern": "needle", "path": "pkg/a.py"}) == "pkg/a.py:1: needle"
    assert reg.run("list_files", {"path": "nope"}).startswith("ERROR")
    assert reg.run("search", {"pattern": "x", "path": ".."}).startswith("ERROR")


def test_search_does_not_follow_links_out_of_the_project(tmp_path):
    work = tmp_path / "work"
    work.mkdir()
    (tmp_path / "secret.txt").write_text("needle", encoding="utf-8")
    try:
        os.symlink(tmp_path / "secret.txt", work / "link.txt")
    except OSError:
        pytest.skip("this machine does not allow creating symlinks")
    reg = registry(work)
    assert "no matches" in reg.run("search", {"pattern": "needle"})
    assert "link.txt" not in reg.run("list_files", {})


def test_same_failing_call_stops_the_run(tmp_path):
    bad = reply(calls=[call("view_file", path="missing.py")])
    result = run(tmp_path, [bad] * 5)
    assert result.stopped == "repeated_error" and result.steps == 3


def test_a_file_change_resets_the_repeat_count(tmp_path):
    bad = reply(calls=[call("view_file", path="missing.py")])
    good = reply(calls=[call("write_file", path="n.txt", content="x")])
    result = run(tmp_path, [bad, bad, good, bad, bad, reply("done")])
    assert result.stopped == "done"


def test_repeat_rule_can_be_switched_off(tmp_path):
    bad = reply(calls=[call("view_file", path="missing.py")])
    result = run(tmp_path, [bad] * 4 + [reply("giving up")], max_repeats=0)
    assert result.stopped == "done" and result.steps == 5


def test_prompt_mentions_only_offered_tools(tmp_path):
    prompt = build_system_prompt({"view_file", "edit_file", "run_command"})
    assert "view_file" in prompt
    assert "search" not in prompt and "write_file" not in prompt and "workspace" not in prompt


def test_drop_rejects_unknown_tool_names(tmp_path):
    result = CliRunner().invoke(app, ["agent", "t", "--workspace", str(tmp_path), "--drop", "serch"])
    assert result.exit_code == 1 and "unknown tool names" in result.output
