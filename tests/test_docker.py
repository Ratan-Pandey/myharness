import pytest

from harness.loop.agent import build_system_prompt
from harness.policy.engine import Policy
from harness.tools import basic
from harness.tools.docker_runner import check_docker, docker_command, docker_run_command


@pytest.fixture
def work(tmp_path):
    root = tmp_path / "work"
    (root / ".git").mkdir(parents=True)
    (root / ".git" / "config").write_text("secret-history", encoding="utf-8")
    (root / ".env").write_text("VALUE=hidden-value", encoding="utf-8")
    return root


def test_container_is_locked_down(work, tmp_path):
    args = docker_command("ls", work, "n", tmp_path / "empty", Policy(work).unreadable)
    text = " ".join(args)
    for part in ("--network none", "--cap-drop ALL", "--pids-limit 256", "--memory 1g",
                 "--read-only", "no-new-privileges", "target=/workspace/.env,readonly",
                 "--tmpfs /workspace/.git"):
        assert part in text
    assert args[-3:] == ["sh", "-c", "ls"]


def test_prompt_names_the_container_system():
    assert "run on Linux" in build_system_prompt(set(), "Linux")


# The tests below start real containers. They are skipped without the image.
real = pytest.mark.skipif(check_docker() != "", reason="sandbox image not available")


def run(work, command):
    return docker_run_command(work, Policy(work).unreadable)(command)


@real
def test_real_writes_reach_the_project_and_user_is_not_root(work):
    assert run(work, "echo hi > out.txt && id -u").startswith("exit code 0")
    assert (work / "out.txt").read_text(encoding="utf-8").strip() == "hi"
    assert "exit code 0\n0\n" != run(work, "id -u")


@real
def test_real_no_network(work):
    code = "import socket; socket.create_connection(('1.1.1.1', 443), 3)"
    assert "unreachable" in run(work, f'python -c "{code}"').lower()


@real
def test_real_secrets_and_git_are_hidden(work):
    result = run(work, "cat .env .git/config")
    assert "hidden-value" not in result and "secret-history" not in result
    assert (work / ".env").read_text(encoding="utf-8") == "VALUE=hidden-value"


@real
def test_real_system_is_read_only_and_pytest_exists(work):
    assert not run(work, "touch /etc/x").startswith("exit code 0")
    assert run(work, "python -m pytest --version").startswith("exit code 0")


@real
def test_real_plain_pytest_can_import_the_project(work):
    (work / "app.py").write_text("X = 1\n", encoding="utf-8")
    (work / "tests").mkdir()
    (work / "tests" / "test_app.py").write_text(
        "from app import X\n\n\ndef test_x():\n    assert X == 1\n", encoding="utf-8"
    )
    assert run(work, "pytest -q -p no:cacheprovider").startswith("exit code 0")


@real
def test_real_timeout_stops_the_container(work, monkeypatch):
    monkeypatch.setattr(basic, "COMMAND_TIMEOUT_S", 5)
    assert "timed out" in run(work, "sleep 60")
