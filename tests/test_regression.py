from typer.testing import CliRunner

from harness.cli import app
from harness.gateway import factory
from harness.gateway.base import Message, ModelResponse, ToolCall, Usage
from harness.policy.engine import Policy
from harness.regression import check_reproduction

NEW = ["A\ttests/regressions/test_double.py"]
BROKEN = "def double(x):\n    return x + 1\n"
TEST = "from app import double\n\n\ndef test_double():\n    assert double(5) == 10\n"


def test_only_one_new_failing_test_counts():
    ran = []

    def runner(result):
        return lambda command: ran.append(command) or result

    report, path = check_reproduction(NEW, runner("exit code 1\n1 failed"))
    assert report.status == "checks_passed" and path == "tests/regressions/test_double.py"
    for result in ("exit code 0\n1 passed", "exit code 2\nImportError", "ERROR: timed out"):
        report, path = check_reproduction(NEW, runner(result))
        assert report.failed and path == "" and "not reproduced" in report.feedback()


def test_other_changes_and_unsafe_names_are_rejected_without_running():
    def runner(command):
        raise AssertionError("nothing may run")

    for changed in (
        [],
        [*NEW, "M\tapp.py"],
        ["M\ttests/regressions/test_old.py"],
        ["A\ttests/regressions/conftest.py"],
        ["A\ttests/regressions/test_a.py; rm -rf x.py"],
    ):
        report, path = check_reproduction(changed, runner)
        assert report.failed and path == ""


def test_writes_can_be_limited_to_one_folder(tmp_path):
    policy = Policy(tmp_path)
    policy.write_only = "tests/regressions/"
    assert policy.check("write", {"path": "app.py"}).action == "deny"
    assert policy.check("write", {"path": "tests/regressions/test_a.py"}).action == "allow"
    assert policy.check("write", {"path": "tests/regressions/../../app.py"}).action == "deny"


def test_a_bug_is_reproduced_first_then_fixed_and_the_test_stays(tmp_path, monkeypatch):
    def call(name, **arguments):
        return [ToolCall(f"id-{name}", name, arguments)]

    replies = [
        call("edit_file", path="app.py", old_text="x + 1", new_text="x * 2"),  # too early
        call("write_file", path="tests/regressions/test_double.py", content=TEST),
        [],
        call("edit_file", path="app.py", old_text="x + 1", new_text="x * 2"),
        [],
    ]
    tasks = []

    class Scripted:
        name = "scripted"

        def chat(self, messages, tools=None, max_tokens=None):
            tasks.append(messages[1].content)
            calls = replies.pop(0)
            return ModelResponse(Message("assistant", "" if calls else "Done.", calls),
                                 Usage(1, 1), 0.1)

    work = tmp_path / "work"
    work.mkdir()
    (work / "app.py").write_text(BROKEN, encoding="utf-8")
    monkeypatch.setattr(factory, "make_client", lambda *a: (Scripted(), "fake"))
    monkeypatch.chdir(tmp_path)
    result = CliRunner().invoke(app, ["agent", "double(5) gives 6", "--bug", "--workspace",
                                      str(work), "--sandbox", "host", "--auto-approve"])
    assert result.exit_code == 0, result.output
    assert "Do NOT fix the bug yet" in tasks[0] and "fails now" in tasks[-1]
    assert "reproduce-first" in result.output or "reproduction step" in result.output
    assert "VERDICT: checks_passed" in result.output
    assert (work / "app.py").read_text() == "def double(x):\n    return x * 2\n"
    assert (work / "tests" / "regressions" / "test_double.py").read_text() == TEST
