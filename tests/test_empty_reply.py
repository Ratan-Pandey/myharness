from harness.events.log import EventLog
from harness.gateway.base import FakeClient, Message, ModelResponse, Usage
from harness.loop.agent import run_agent
from harness.tools.files import make_v2_tools
from harness.tools.registry import ToolRegistry


def run(tmp_path, *replies, **kwargs):
    script = [
        ModelResponse(message=Message(role="assistant", content=text),
                      usage=Usage(1, 1), latency_s=0.1)
        for text in replies
    ]
    return run_agent(FakeClient(script), "t", ToolRegistry(make_v2_tools(tmp_path)),
                     EventLog(tmp_path / "s.jsonl"), **kwargs)


def test_empty_reply_is_not_accepted_as_done(tmp_path):
    result = run(tmp_path, "", "I cannot do it because the file is missing.")
    assert result.steps == 2 and "cannot" in result.final_text


def test_it_asks_only_once(tmp_path):
    result = run(tmp_path, "", "")
    assert result.stopped == "done" and result.steps == 2


def test_rule_can_be_switched_off(tmp_path):
    assert run(tmp_path, "", completion_gate=False).steps == 1
