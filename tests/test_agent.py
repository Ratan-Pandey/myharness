import json

from harness.events.log import EventLog
from harness.gateway.base import FakeClient, Message, ModelResponse, ToolCall, Usage
from harness.loop.agent import run_agent
from harness.tools.basic import make_basic_tools
from harness.tools.registry import ToolRegistry


def reply(content="", calls=None, tokens=(10, 5)):
    return ModelResponse(
        message=Message(role="assistant", content=content, tool_calls=calls or []),
        usage=Usage(*tokens),
        latency_s=0.1,
    )


def call(name, **arguments):
    return ToolCall(id=f"id-{name}", name=name, arguments=arguments)


def read_events(tmp_path):
    lines = (tmp_path / "logs" / "s.jsonl").read_text(encoding="utf-8").splitlines()
    return [json.loads(line) for line in lines]


def test_full_loop_writes_runs_and_finishes(tmp_path):
    work = tmp_path / "work"
    work.mkdir()
    script = [
        reply(calls=[call("write_file", path="hello.txt", content="hi there")]),
        reply(calls=[call("run_command", command="echo done")]),
        reply(content="All finished."),
    ]
    client = FakeClient(script)
    reg = ToolRegistry(make_basic_tools(work))
    log = EventLog(tmp_path / "logs" / "s.jsonl")
    result = run_agent(client, "make a file", reg, log)
    assert result.stopped == "done"
    assert result.steps == 3
    assert result.final_text == "All finished."
    assert (work / "hello.txt").read_text() == "hi there"
    assert result.prompt_tokens == 30 and result.completion_tokens == 15
    types = [e["type"] for e in read_events(tmp_path)]
    assert types[0] == "task" and types[-1] == "stop"
    assert types.count("tool_result") == 2


def test_denied_command_does_not_run(tmp_path):
    work = tmp_path / "work"
    work.mkdir()
    script = [
        reply(calls=[call("run_command", command="echo x > made.txt")]),
        reply(content="ok"),
    ]
    client = FakeClient(script)
    reg = ToolRegistry(make_basic_tools(work))
    log = EventLog(tmp_path / "logs" / "s.jsonl")
    result = run_agent(client, "t", reg, log, approve=lambda tool, args: False)
    assert result.stopped == "done"
    assert not (work / "made.txt").exists()
    denied = next(e for e in read_events(tmp_path) if e["type"] == "tool_result")
    assert denied["approved"] is False


def test_step_limit(tmp_path):
    work = tmp_path / "work"
    work.mkdir()
    script = [reply(calls=[call("run_command", command="echo a")]) for _ in range(5)]
    client = FakeClient(script)
    reg = ToolRegistry(make_basic_tools(work))
    log = EventLog(tmp_path / "logs" / "s.jsonl")
    result = run_agent(client, "t", reg, log, max_steps=3)
    assert result.stopped == "step_limit"
    assert result.steps == 3


def test_token_limit(tmp_path):
    work = tmp_path / "work"
    work.mkdir()
    script = [reply(calls=[call("run_command", command="echo a")], tokens=(900, 200))] * 5
    client = FakeClient(script)
    reg = ToolRegistry(make_basic_tools(work))
    log = EventLog(tmp_path / "logs" / "s.jsonl")
    result = run_agent(client, "t", reg, log, max_total_tokens=1000)
    assert result.stopped == "token_limit"
    assert result.steps == 1


def test_tool_errors_go_back_to_the_model(tmp_path):
    work = tmp_path / "work"
    work.mkdir()
    script = [
        reply(calls=[call("read_file", path="missing.py")]),
        reply(content="It does not exist."),
    ]
    client = FakeClient(script)
    reg = ToolRegistry(make_basic_tools(work))
    log = EventLog(tmp_path / "logs" / "s.jsonl")
    result = run_agent(client, "t", reg, log)
    assert result.stopped == "done"
    first = next(e for e in read_events(tmp_path) if e["type"] == "tool_result")
    assert "does not exist" in first["result"]


def test_tool_call_written_as_text_is_still_executed(tmp_path):
    work = tmp_path / "work"
    work.mkdir()
    text_call = '{"name": "write_file", "parameters": {"path": "t.txt", "content": "ok"}}'
    script = [reply(content="Writing now. " + text_call), reply(content="Done.")]
    client = FakeClient(script)
    reg = ToolRegistry(make_basic_tools(work))
    log = EventLog(tmp_path / "logs" / "s.jsonl")
    result = run_agent(client, "t", reg, log)
    assert result.stopped == "done"
    assert (work / "t.txt").read_text() == "ok"
    assert any(e["type"] == "fallback_tool_call" for e in read_events(tmp_path))


def test_malformed_call_is_not_sent_for_approval(tmp_path):
    work = tmp_path / "work"
    work.mkdir()
    asked = []
    script = [
        reply(calls=[call("run_command", cmd="echo hi")]),
        reply(content="giving up"),
    ]
    client = FakeClient(script)
    reg = ToolRegistry(make_basic_tools(work))
    log = EventLog(tmp_path / "logs" / "s.jsonl")
    run_agent(client, "t", reg, log, approve=lambda tool, args: asked.append(args) or True)
    assert asked == []
    first = next(e for e in read_events(tmp_path) if e["type"] == "tool_result")
    assert first["approved"] is None
    assert "Expected arguments" in first["result"]




def test_model_that_invents_a_tool_name_gets_corrected(tmp_path):
    work = tmp_path / "work"
    work.mkdir()
    wrong = (
        "<tool_call><function=create_file><parameter=file_path>\ncalc.py\n</parameter>"
        "<parameter=content>\nprint(1)\n</parameter></function></tool_call>"
    )
    script = [
        reply(content=wrong),
        reply(calls=[call("write_file", path="calc.py", content="print(1)\n")]),
        reply(content="Done."),
    ]
    client = FakeClient(script)
    reg = ToolRegistry(make_basic_tools(work))
    log = EventLog(tmp_path / "logs" / "s.jsonl")
    result = run_agent(client, "t", reg, log)
    assert result.stopped == "done" and result.steps == 3
    assert (work / "calc.py").read_text() == "print(1)\n"
    first = next(e for e in read_events(tmp_path) if e["type"] == "tool_result")
    assert "unknown tool 'create_file'" in first["result"]





def test_gate_makes_agent_fix_a_failed_run_before_finishing(tmp_path):
    work = tmp_path / "work"
    work.mkdir()
    script = [
        reply(calls=[call("run_command", command="exit 1")]),
        reply(content="Done."),  # gate: last command failed, so this is not accepted
        reply(calls=[call("run_command", command="echo ok")]),
        reply(content="Fixed and verified."),
    ]
    client = FakeClient(script)
    reg = ToolRegistry(make_basic_tools(work))
    log = EventLog(tmp_path / "logs" / "s.jsonl")
    result = run_agent(client, "t", reg, log)
    assert result.stopped == "done"
    assert result.final_text == "Fixed and verified."
    assert result.steps == 4
    assert any(e["type"] == "nudge" for e in read_events(tmp_path))


def test_gate_gives_up_after_two_nudges(tmp_path):
    work = tmp_path / "work"
    work.mkdir()
    script = [
        reply(calls=[call("run_command", command="exit 1")]),
        reply(content="Done."),
        reply(content="Still done."),
        reply(content="Really done."),
    ]
    client = FakeClient(script)
    reg = ToolRegistry(make_basic_tools(work))
    log = EventLog(tmp_path / "logs" / "s.jsonl")
    result = run_agent(client, "t", reg, log)
    assert result.stopped == "done"
    assert result.final_text == "Really done."
    assert sum(e["type"] == "nudge" for e in read_events(tmp_path)) == 2    



def test_gate_can_be_switched_off(tmp_path):
    work = tmp_path / "work"
    work.mkdir()
    script = [reply(calls=[call("run_command", command="exit 1")]), reply(content="Done.")]
    client = FakeClient(script)
    reg = ToolRegistry(make_basic_tools(work))
    log = EventLog(tmp_path / "logs" / "s.jsonl")
    result = run_agent(client, "t", reg, log, completion_gate=False)
    assert result.steps == 2 and result.final_text == "Done."
    assert not any(e["type"] == "nudge" for e in read_events(tmp_path))  



def test_code_shown_but_not_applied_gets_one_reminder(tmp_path):
    work = tmp_path / "work"
    work.mkdir()
    shown = "Here is the fix:\n```\nx = 1\n```"
    script = [
        reply(content=shown),
        reply(calls=[call("write_file", path="x.py", content="x = 1\n")]),
        reply(content="Applied:\n```\nx = 1\n```"),
    ]
    client = FakeClient(script)
    reg = ToolRegistry(make_basic_tools(work))
    log = EventLog(tmp_path / "logs" / "s.jsonl")
    result = run_agent(client, "fix it", reg, log)
    assert result.steps == 3 and (work / "x.py").is_file()
    assert sum(e["type"] == "nudge" for e in read_events(tmp_path)) == 1      