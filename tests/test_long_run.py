import httpx

from harness.events.log import EventLog
from harness.gateway.base import FakeClient, Message, ModelResponse, ToolCall, Usage
from harness.gateway.openai_compat import OpenAICompatClient
from harness.loop.agent import run_agent
from harness.tools.files import make_v2_tools
from harness.tools.registry import ToolRegistry
from harness.verify import Check, Report, write_proof


def reply(calls=()):
    message = Message("assistant", "" if calls else "Done.", list(calls))
    return ModelResponse(message, Usage(1, 1), 0.1)


def test_a_garbled_reply_is_asked_again(monkeypatch):
    monkeypatch.setenv("TEST_KEY", "secret")
    garbled = {"error": {"code": "output_parse_failed", "failed_generation": ""}}
    good = {"choices": [{"message": {"content": "hello"}}]}
    replies = [httpx.Response(400, json=garbled), httpx.Response(200, json=good)]
    http = httpx.Client(transport=httpx.MockTransport(lambda request: replies.pop(0)))
    client = OpenAICompatClient("m", "https://example.test/v1", "TEST_KEY", http=http)
    assert client.chat([Message("user", "hi")]).message.content == "hello"
    assert replies == []


def test_garbled_replies_do_not_use_up_the_rate_limit_waits(monkeypatch):
    monkeypatch.setenv("TEST_KEY", "secret")
    garbled = httpx.Response(400, json={"error": {"code": "output_parse_failed"}})
    busy = httpx.Response(429, json={"error": {"message": "try again in 1s"}})
    good = httpx.Response(200, json={"choices": [{"message": {"content": "hello"}}]})
    replies = [garbled, garbled, garbled, *[busy] * 6, good]
    http = httpx.Client(transport=httpx.MockTransport(lambda request: replies.pop(0)))
    client = OpenAICompatClient("m", "https://example.test/v1", "TEST_KEY", http=http,
                                sleep=lambda seconds: None)
    assert client.chat([Message("user", "hi")]).message.content == "hello"


def test_an_invented_tool_prefix_is_removed(tmp_path):
    (tmp_path / "a.py").write_text("x = 1\n", encoding="utf-8")
    client = FakeClient([reply([ToolCall("1", "repo_browser.view_file", {"path": "a.py"})]),
                         reply()])
    log = EventLog(tmp_path / "log.jsonl")
    run_agent(client, "t", ToolRegistry(make_v2_tools(tmp_path)), log)
    text = log.path.read_text(encoding="utf-8")
    assert "x = 1" in text and "unknown tool" not in text


def test_a_run_stopped_by_a_limit_is_not_reported_as_passed(tmp_path):
    report = Report("checks_passed", [Check("tests", "pytest", "passed", "1 passed")])
    changed = ["M\ta.py"]
    assert write_proof(tmp_path / "a.json", report, changed, stopped="done") == "checks_passed"
    for stopped in ("token_limit", "step_limit", "repeated_error"):
        assert write_proof(tmp_path / "b.json", report, changed, stopped=stopped) == "incomplete"
