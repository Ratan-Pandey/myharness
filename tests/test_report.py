from typer.testing import CliRunner

from harness.cli import app
from harness.events.log import EventLog
from harness.events.summary import markdown_table, summarize


def write_session(path):
    log = EventLog(path)
    log.emit("task", task="t", model="m1")
    log.emit("model_response", step=1, content="", tool_calls=[], prompt_tokens=100,
             completion_tokens=20, latency_s=1.5)
    log.emit("tool_result", step=1, tool="run_command", arguments={}, approved=True, result="exit code 0\nok")
    log.emit("tool_result", step=1, tool="read_file", arguments={}, approved=None, result="ERROR: nope")
    log.emit("nudge", step=2, count=1)
    log.emit("fallback_tool_call", step=2, count=1)
    log.emit("model_response", step=2, content="done", tool_calls=[], prompt_tokens=150,
             completion_tokens=10, latency_s=2.0)
    log.emit("stop", reason="done", steps=2)


def test_summarize_counts_everything(tmp_path):
    path = tmp_path / "s.jsonl"
    write_session(path)
    s = summarize(path)
    assert s["model"] == "m1" and s["stopped"] == "done" and s["steps"] == 2
    assert (s["tokens_in"], s["tokens_out"], s["model_seconds"]) == (250, 30, 3.5)
    assert (s["tool_calls"], s["tool_errors"], s["commands_run"]) == (2, 1, 1)
    assert (s["nudges"], s["text_tool_calls"]) == (1, 1)


def test_table_has_one_row_per_log(tmp_path):
    path = tmp_path / "s.jsonl"
    write_session(path)
    table = markdown_table([summarize(path), summarize(path)])
    assert len(table.splitlines()) == 4  # header, divider, two rows


def test_report_command_reads_newest_logs(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    write_session(tmp_path / ".harness" / "logs" / "session-1.jsonl")
    result = CliRunner().invoke(app, ["report"])
    assert result.exit_code == 0
    assert "session-1.jsonl" in result.output and "m1" in result.output