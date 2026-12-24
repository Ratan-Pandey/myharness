"""Run commands in a throwaway container: no network, not root, limited memory and processes."""

from __future__ import annotations

import os
import subprocess
import tempfile
import uuid
from collections.abc import Callable
from pathlib import Path

from harness.tools import basic
from harness.tools.process import run_limited

IMAGE = "myharness-sandbox"
BUILD_HINT = "Start Docker Desktop, then run: docker build -t myharness-sandbox docker"


def check_docker(image: str = IMAGE) -> str:
    """Return an empty string if the sandbox can be used, otherwise what is wrong."""
    try:
        done = subprocess.run(["docker", "image", "inspect", image], capture_output=True,
                              encoding="utf-8", errors="replace", timeout=30, check=False)
    except (OSError, subprocess.TimeoutExpired) as e:
        return f"Docker is not usable ({e}). {BUILD_HINT}"
    if done.returncode != 0:
        return f"{done.stderr.strip()[:200]}. {BUILD_HINT}"
    return ""


def _mount(source: Path, target: str, readonly: bool = False) -> list[str]:
    if "," in str(source) or "," in target:
        raise ValueError("Docker cannot mount a path that contains a comma")
    value = f"type=bind,source={source},target={target}"
    return ["--mount", value + (",readonly" if readonly else "")]


def docker_command(
    command: str, workspace: Path, name: str, empty: Path,
    hidden: Callable[[str], bool] | None = None, image: str = IMAGE,
) -> list[str]:
    root = workspace.resolve()
    user = "1000:1000" if os.name == "nt" else f"{os.getuid()}:{os.getgid()}"
    args = [
        "docker", "run", "--rm", "--name", name,
        "--network", "none",
        "--user", user,
        "--cap-drop", "ALL", "--security-opt", "no-new-privileges",
        "--memory", "1g", "--memory-swap", "1g", "--cpus", "2", "--pids-limit", "256",
        "--read-only", "--tmpfs", "/tmp",
        "--env", "HOME=/tmp", "--env", "PYTHONDONTWRITEBYTECODE=1",
        # So plain "pytest" imports the project just as "python -m pytest" does.
        "--env", "PYTHONPATH=/workspace",
        "--workdir", "/workspace",
        *_mount(root, "/workspace"),
    ]
    # Cover secret files, the Git folder and the harness's memory, so code in the container
    # cannot read the first two or plant instructions for later runs in the third.
    (root / ".harness").mkdir(exist_ok=True)
    for path in sorted(root.rglob("*")):
        relative = path.relative_to(root).as_posix()
        if ".git" in relative.split("/")[:-1]:
            continue
        if path.name in (".git", ".harness") and path.is_dir():
            args += ["--tmpfs", f"/workspace/{relative}"]
        elif path.is_file() and not path.is_symlink() and (
            path.name == ".git" or (hidden and hidden(relative))
        ):
            args += _mount(empty, f"/workspace/{relative}", readonly=True)
    return [*args, image, "sh", "-c", command]


def docker_run_command(
    workspace: Path, hidden: Callable[[str], bool] | None = None, image: str = IMAGE
) -> Callable[..., str]:
    """A replacement handler for the run_command tool."""

    def run_command(command: str) -> str:
        name = f"myharness-{uuid.uuid4().hex[:12]}"
        with tempfile.TemporaryDirectory() as folder:
            empty = Path(folder) / "empty"
            empty.touch()
            args = docker_command(command, workspace, name, empty, hidden, image)
            try:
                code, output, problem = run_limited(
                    args, workspace.resolve(), basic.safe_env(),
                    basic.COMMAND_TIMEOUT_S, basic.MAX_OUTPUT_CHARS,
                )
            finally:
                # Killing the docker client does not stop the container.
                subprocess.run(["docker", "rm", "--force", name], capture_output=True,
                               check=False, timeout=30)
        if problem:
            return f"ERROR: {problem}\n{output}"
        if code == 125:
            return f"ERROR: the sandbox could not start, nothing was run.\n{output}"
        return f"exit code {code}\n{output}"

    return run_command
