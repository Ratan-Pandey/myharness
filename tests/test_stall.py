from harness.compaction import Compactor
from harness.events.log import EventLog
from harness.gateway.base import Message, ModelResponse, ToolCall, Usage
from harness.loop.agent import run_agent
from harness.tools.files import make_v2_tools
from harness.tools.registry import ToolRegistry


class Scripted:
    name = "scripted"

    def __init__(self, calls):
        self.calls = list(calls)
        self.seen = []

    def chat(self, messages, tools=None, max_tokens=None):
        self.seen.append(messages[-1].content)
        calls = [ToolCall(f"c{len(self.seen)}", *self.calls.pop(0))] if self.calls else []
        return ModelResponse(Message("assistant", "" if calls else "Done.", calls),
                             Usage(1, 1), 0.1)


def run(tmp_path, client):
    (tmp_path / "a.py").write_text("x = 1\n", encoding="utf-8")
    return run_agent(client, "t", ToolRegistry(make_v2_tools(tmp_path)),
                     EventLog(tmp_path / "log.jsonl"), max_steps=40)


VIEW = ("view_file", {"path": "a.py"})
LIST = ("list_files", {})


def test_repeating_without_a_change_warns_and_then_stops(tmp_path):
    client = Scripted([VIEW, LIST] * 20)
    result = run(tmp_path, client)
    assert result.stopped == "no_progress"
    assert result.steps == 12  # 2 new calls, then 10 repeats
    warnings = [text for text in client.seen if text.startswith("You keep repeating")]
    assert len(warnings) == 3


def test_a_file_change_resets_the_count(tmp_path):
    edits = []
    for i in range(1, 8):
        edits += [VIEW, VIEW, VIEW,
                  ("edit_file", {"path": "a.py", "old_text": f"x = {i}", "new_text": f"x = {i + 1}"})]
    client = Scripted(edits)
    assert run(tmp_path, client).stopped == "done"
    assert not any(text.startswith("You keep repeating") for text in client.seen)


def test_the_summary_keeps_what_listings_and_searches_found():
    def step(number, name, result, **arguments):
        call = ToolCall(f"c{number}", name, arguments)
        return [Message("assistant", "", [call]), Message("tool", result, tool_call_id=call.id)]

    messages = [Message("system", "rules"), Message("user", "task")]
    messages += step(0, "list_files", "rules/a.py\nrules/b.py", path="rules")
    found = "rules/a.py:2: return amount\nrules/b.py:2: return amount"
    for i in (1, 2):
        messages += step(i, "search", found, path="rules", pattern="return")
    for i in range(3, 9):
        messages += step(i, "view_file", "y" * 2000, path=f"f{i}.py")
    summary = Compactor(600, min_history=0).fit(messages)[2].content
    assert "- list_files rules: rules/a.py, rules/b.py" in summary
    assert summary.count("- search 'return' in rules: 2 matches in rules/a.py, rules/b.py") == 1
