import subprocess

import pytest

from harness.checkpoints import CheckpointError, Checkpoints
from harness.gateway.base import ToolCall
from harness.loop.execute import execute_call
from harness.tools.files import make_v2_tools
from harness.tools.registry import ToolRegistry


@pytest.fixture
def work(tmp_path):
    root = tmp_path / "work"
    root.mkdir()
    (root / "a.txt").write_bytes(b"one\r\ntwo\n")
    return root


def store(work):
    return Checkpoints(work, work.parent / "store")


def test_restore_reverts_deletes_and_brings_back_exact_bytes(work):
    (work / "gone.txt").write_text("keep me", encoding="utf-8")
    (work / ".gitattributes").write_text("* text eol=lf\n", encoding="utf-8")
    cp = store(work)
    first = cp.save("start")
    (work / "a.txt").write_text("changed", encoding="utf-8")
    (work / "gone.txt").unlink()
    (work / "new").mkdir()
    (work / "new" / "b.txt").write_text("new", encoding="utf-8")
    assert "new/b.txt" in cp.changes(first)
    cp.restore(first)
    assert (work / "a.txt").read_bytes() == b"one\r\ntwo\n"
    assert (work / "gone.txt").read_text(encoding="utf-8") == "keep me"
    assert not (work / "new" / "b.txt").exists()


def test_a_restore_can_be_reversed(work):
    cp = store(work)
    first = cp.save("start")
    (work / "a.txt").write_text("later", encoding="utf-8")
    safety = cp.restore(first)
    cp.restore(safety)
    assert (work / "a.txt").read_text(encoding="utf-8") == "later"


def test_secret_files_are_never_copied_or_removed(work):
    cp = store(work)
    first = cp.save("start")
    (work / ".env").write_text("x=1", encoding="utf-8")
    cp.save("with env")
    cp.restore(first)
    assert (work / ".env").exists()
    assert ".env" not in cp._git("log", "--all", "--name-only", "--format=")


def test_the_projects_own_git_is_untouched(work):
    subprocess.run(["git", "init", "--quiet"], cwd=work, check=True)
    before = sorted(p.name for p in (work / ".git").iterdir())
    cp = store(work)
    cp.restore(cp.save("start"))
    assert sorted(p.name for p in (work / ".git").iterdir()) == before


def test_bad_id_and_unsafe_store_are_rejected(work):
    cp = store(work)
    cp.save("start")
    for bad in ("--help", "HEAD", "0000000"):
        with pytest.raises(CheckpointError):
            cp.restore(bad)
    with pytest.raises(CheckpointError):
        Checkpoints(work, work / "inside")


def test_agent_write_is_saved_first(work):
    cp = store(work)
    call = ToolCall(id="1", name="write_file", arguments={"path": "a.txt", "content": "agent"})
    execute_call(call, ToolRegistry(make_v2_tools(work)), None, None, cp)
    newest = cp.list()[0]
    assert "before write_file: a.txt" in newest
    cp.restore(newest.split()[0])
    assert (work / "a.txt").read_bytes() == b"one\r\ntwo\n"


def test_no_checkpoint_means_no_change(work):
    class Broken:
        def save(self, label):
            raise CheckpointError("disk full")

    call = ToolCall(id="1", name="write_file", arguments={"path": "a.txt", "content": "agent"})
    outcome = execute_call(call, ToolRegistry(make_v2_tools(work)), None, None, Broken())
    assert outcome.result.startswith("ERROR")
    assert (work / "a.txt").read_bytes() == b"one\r\ntwo\n"
