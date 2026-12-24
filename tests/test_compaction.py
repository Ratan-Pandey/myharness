import json

from harness.compaction import MARK, Compactor, estimate_tokens
from harness.events.log import EventLog
from harness.gateway.base import Message, ModelResponse, ToolCall, Usage
from harness.loop.agent import run_agent
from harness.tools.files import make_v2_tools
from harness.tools.registry import ToolRegistry


def step(number, name="view_file", result="x" * 2000, **arguments):
    call = ToolCall(f"c{number}", name, arguments or {"path": f"f{number}.py"})
    return [
        Message("assistant", "", [call]),
        Message("tool", result, tool_call_id=call.id),
    ]


def history(steps):
    start = [Message("system", "rules"), Message("user", "THE TASK")]
    return start + [m for group in steps for m in group]


def pairs_are_intact(messages):
    open_ids = set()
    for m in messages:
        open_ids.update(c.id for c in m.tool_calls)
        if m.role == "tool" and m.tool_call_id not in open_ids:
            return False
    return True


def test_small_history_is_left_alone():
    messages = history([step(1)])
    assert Compactor(5000).fit(messages) is messages
    assert Compactor(0).fit(history([step(i) for i in range(50)]))[-1].content == "x" * 2000


def test_a_budget_too_small_to_work_in_is_raised():
    reads = [step(i, result="line\n" * 60) for i in range(8)]  # about 600 tokens in all
    messages = history(reads)
    assert Compactor(100).fit(messages, overhead_tokens=900) is messages
    long = history([step(i) for i in range(30)])
    fitted = Compactor(100).fit(long, overhead_tokens=900)
    assert 1000 < estimate_tokens(fitted) <= 2000  # cut, but never to nothing


def test_old_results_are_shortened_and_new_ones_kept():
    messages = history([step(i) for i in range(6)])
    fitted = Compactor(2000, min_history=0).fit(messages)
    assert estimate_tokens(fitted) <= 2000
    assert fitted[1].content == "THE TASK"
    assert fitted[-1].content == "x" * 2000 and fitted[-3].content == "x" * 2000
    assert MARK in fitted[3].content
    assert messages[3].content == "x" * 2000  # the caller's objects are not changed
    assert pairs_are_intact(fitted)


def test_removed_steps_leave_one_line_each_and_the_changed_files():
    steps = [step(0, "edit_file", "edited a.py", path="a.py", old_text="o" * 900, new_text="n")]
    steps += [step(1, "run_command", "exit code 1\n" + "boom\n" * 300, command="pytest")]
    steps += [step(i) for i in range(2, 30)]
    compactor = Compactor(1500, min_history=0)
    fitted = compactor.fit(history(steps))
    summary = fitted[2].content
    assert "Files you have changed so far: a.py" in summary
    assert pairs_are_intact(fitted)
    # A second round must keep one summary, not stack a new one on the old one.
    again = compactor.fit(fitted + [m for i in range(30, 45) for m in step(i)])
    assert sum(m.content.startswith(f"{MARK}] Your own") for m in again) == 1
    assert "Files you have changed so far: a.py" in again[2].content


def test_the_summary_says_what_was_done_and_when_to_stop():
    steps = [step(0, "edit_file", "edited a.py", path="a.py",
                  old_text="def f():\n    return 1", new_text="def f():\n    return 2")]
    steps += [step(1, "run_command", "exit code 0\n4 passed", command="python -m pytest -q")]
    steps += [step(i) for i in range(2, 12)]
    summary = Compactor(1000, min_history=0).fit(history(steps))[2].content
    assert "- edit_file a.py: ok, it now has: return 2" in summary
    assert "- run_command python -m pytest -q: exit code 0" in summary
    assert "do not repeat them" in summary and "call no tool" in summary


def test_a_60_step_run_stays_inside_the_budget_and_keeps_the_task(tmp_path):
    for i in range(60):
        (tmp_path / f"f{i}.py").write_text(f"value_{i} = {i}\n" * 80, encoding="utf-8")
    sizes, tasks, intact = [], [], []

    class Reader:
        name = "reader"
        count = 0

        def chat(self, messages, tools=None, max_tokens=None):
            sizes.append(estimate_tokens(messages) + len(json.dumps(tools)) // 4)
            tasks.append(messages[1].content)
            intact.append(pairs_are_intact(messages))
            self.count += 1
            calls = []
            if self.count < 60:
                calls = [ToolCall(f"c{self.count}", "view_file", {"path": f"f{self.count}.py"})]
            return ModelResponse(Message("assistant", "" if calls else "Done.", calls),
                                 Usage(1, 1), 0.1)

    log = EventLog(tmp_path / "log.jsonl")
    result = run_agent(Reader(), "THE TASK", ToolRegistry(make_v2_tools(tmp_path)), log,
                       max_steps=60, context_tokens=5000)
    assert result.stopped == "done" and result.steps == 60
    assert max(sizes) <= 5000
    assert set(tasks) == {"THE TASK"} and all(intact)
    assert '"type": "compaction"' in log.path.read_text(encoding="utf-8")


def test_a_placeholder_cannot_be_written_into_a_file(tmp_path):
    replies = [
        [ToolCall("c1", "write_file", {"path": "a.py", "content": f"{MARK}: 900 characters]"})],
        [],
        [],  # the harness asks once more, because the only write failed
    ]

    class Scripted:
        name = "scripted"

        def chat(self, messages, tools=None, max_tokens=None):
            calls = replies.pop(0)
            return ModelResponse(Message("assistant", "" if calls else "ok", calls),
                                 Usage(1, 1), 0.1)

    run_agent(Scripted(), "t", ToolRegistry(make_v2_tools(tmp_path)),
              EventLog(tmp_path / "log.jsonl"))
    assert not (tmp_path / "a.py").exists()
