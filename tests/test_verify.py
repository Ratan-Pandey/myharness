import json

from harness.checkpoints import Checkpoints
from harness.events.log import EventLog
from harness.gateway.base import FakeClient, Message, ModelResponse, ToolCall, Usage
from harness.loop.agent import run_agent
from harness.loop.execute import execute_call
from harness.tools.basic import safe_env
from harness.tools.files import make_v2_tools
from harness.tools.registry import ToolRegistry
from harness.verify import Check, Report, run_checks, write_proof


def reply(content):
    return ModelResponse(message=Message(role="assistant", content=content),
                         usage=Usage(1, 1), latency_s=0.1)


def project(tmp_path, *names):
    for name in names:
        (tmp_path / name).write_text("x = 1\n", encoding="utf-8")
    return tmp_path


def test_passing_tests_are_proof_but_lint_alone_is_not(tmp_path):
    ok = lambda command: "exit code 0\n3 passed"
    assert run_checks(project(tmp_path, "app.py"), ok).status == "unverified"
    assert run_checks(project(tmp_path, "test_app.py"), ok).status == "checks_passed"


def test_failures_skips_and_missing_tools(tmp_path):
    work = project(tmp_path, "test_app.py")

    def results(tests, lint="exit code 0\n"):
        return run_checks(work, lambda c: lint if c.startswith("ruff") else tests).status

    assert results("exit code 1\n1 failed") == "checks_failed"
    assert results("ERROR: command timed out after 60 seconds") == "checks_failed"
    assert results("exit code 5\nno tests ran") == "unverified"
    assert results("exit code 0\n2 skipped") == "unverified"
    assert results("ERROR: not approved") == "unverified"
    assert results("exit code 0\n1 passed", "exit code 127\nsh: ruff: not found") == "checks_passed"


def test_passing_checks_with_no_change_are_not_proof(tmp_path):
    report = Report("checks_passed", [Check("tests", "pytest", "passed", "1 passed")])
    assert write_proof(tmp_path / "p.json", report, [], task="t") == "unverified"
    assert write_proof(tmp_path / "p.json", report, ["M\ta.py"], task="t") == "checks_passed"
    assert json.loads((tmp_path / "p.json").read_text(encoding="utf-8"))["task"] == "t"


def run(tmp_path, reports, replies):
    queue = list(reports)
    registry = ToolRegistry(make_v2_tools(tmp_path))
    return run_agent(FakeClient([reply(r) for r in replies]), "t", registry,
                     EventLog(tmp_path / "s.jsonl"), verify=lambda: queue.pop(0))


FAILED = Report("checks_failed", [Check("tests", "pytest", "failed", "boom")])
PASSED = Report("checks_passed", [Check("tests", "pytest", "passed", "1 passed")])


def test_failed_checks_go_back_to_the_model(tmp_path):
    result = run(tmp_path, [FAILED, PASSED], ["done", "fixed"])
    assert result.stopped == "done" and result.steps == 2 and result.report is PASSED


def test_retries_are_limited(tmp_path):
    result = run(tmp_path, [FAILED] * 4, ["done"] * 4)
    assert result.stopped == "verification_failed" and result.steps == 4


def test_changed_since_lists_the_files(tmp_path):
    work = tmp_path / "w"
    work.mkdir()
    store = Checkpoints(work, tmp_path / "store")
    start = store.save("start")
    assert store.changed_since(start) == []
    (work / "a.py").write_text("x", encoding="utf-8")
    assert store.changed_since(start) == ["A\ta.py"]


def test_extra_arguments_are_ignored_for_read_tools_only(tmp_path):
    registry = ToolRegistry(make_v2_tools(project(tmp_path, "app.py")))

    def call(name, **arguments):
        return execute_call(ToolCall(id="1", name=name, arguments=arguments),
                            registry, None, None).result

    listed = call("list_files", depth=3)
    assert "app.py" in listed and "ignored unsupported argument: depth" in listed
    assert call("write_file", path="n.py", content="", mode="w").startswith("ERROR")
    assert not (tmp_path / "n.py").exists()


def test_commands_do_not_write_bytecode():
    assert safe_env()["PYTHONDONTWRITEBYTECODE"] == "1"
