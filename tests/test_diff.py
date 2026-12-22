import pytest

from harness.gateway.base import ToolCall
from harness.loop.execute import execute_call
from harness.policy.engine import Policy
from harness.tools.files import make_v2_tools
from harness.tools.registry import ToolRegistry


@pytest.fixture
def work(tmp_path):
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_a.py").write_bytes(b"a = 1\r\nb = 2\r\n")
    return tmp_path


def edit(old="b = 2", new="b = 3", path="tests/test_a.py"):
    return ToolCall(id="1", name="edit_file",
                    arguments={"path": path, "old_text": old, "new_text": new})


def parts(work):
    return ToolRegistry(make_v2_tools(work)), Policy(work)


def content(work):
    return (work / "tests" / "test_a.py").read_bytes()


def test_preview_shows_only_the_changed_line_and_writes_nothing(work):
    registry, _ = parts(work)
    diff = registry.plan("edit_file", edit().arguments).diff()
    assert "-b = 2" in diff and "+b = 3" in diff and "-a = 1" not in diff
    assert content(work) == b"a = 1\r\nb = 2\r\n"


def test_edit_keeps_windows_line_endings(work):
    registry, _ = parts(work)
    registry.run("edit_file", edit().arguments)
    assert content(work) == b"a = 1\r\nb = 3\r\n"


def test_hidden_characters_are_shown(work):
    registry, _ = parts(work)
    diff = registry.plan("write_file", {"path": "n.txt", "content": "ok\x1b[2K\u202e\n"}).diff()
    assert "\x1b" not in diff and "\u202e" not in diff and "\\x1b" in diff


def test_missing_final_newline_is_shown(work):
    registry, _ = parts(work)
    args = {"path": "tests/test_a.py", "content": "a = 1\nb = 2"}
    assert "No newline at end of file" in registry.plan("write_file", args).diff()


def test_edit_that_cannot_apply_is_not_asked(work):
    registry, policy = parts(work)
    asked = []
    outcome = execute_call(edit(old="zzz"), registry, policy, lambda *a: asked.append(a) or True)
    assert not asked and outcome.result.startswith("ERROR")


def test_file_changed_during_approval_is_not_overwritten(work):
    registry, policy = parts(work)

    def approve(name, args):
        (work / "tests" / "test_a.py").write_bytes(b"b = 2\nmine = True\n")
        return True

    outcome = execute_call(edit(), registry, policy, approve)
    assert "changed while waiting" in outcome.result
    assert content(work) == b"b = 2\nmine = True\n"


def test_approved_edit_is_applied(work):
    registry, policy = parts(work)
    outcome = execute_call(edit(), registry, policy, lambda *a: True)
    assert outcome.approved and b"b = 3" in content(work)
