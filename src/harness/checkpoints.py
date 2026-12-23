"""Undo with a shadow git repository kept outside the project folder.

The project's own .git is never touched. Files ignored by .gitignore, the folders in
EXCLUDED and secret files are not saved, so undo cannot bring them back.
"""

from __future__ import annotations

import hashlib
import os
import re
import subprocess
from pathlib import Path

DEFAULT_STORE = Path.home() / ".myharness" / "checkpoints"
EXCLUDED = [".venv/", "venv/", "node_modules/", "__pycache__/", ".pytest_cache/",
            ".ruff_cache/", ".harness/", ".env", ".env.*", "*.pem", "*.key",
            "id_rsa*", "id_ed25519*"]


class CheckpointError(RuntimeError):
    pass


class Checkpoints:
    def __init__(self, workspace: Path, store: Path = DEFAULT_STORE) -> None:
        self.root = workspace.resolve()
        if self.root in (Path.home().resolve(), Path(self.root.anchor)):
            raise CheckpointError("use a project folder, not your home folder or a whole drive")
        if not self.root.is_dir():
            raise CheckpointError(f"folder {self.root} does not exist")
        key = hashlib.sha256(os.path.normcase(str(self.root)).encode()).hexdigest()[:16]
        self.git_dir = store.resolve() / key
        if self.git_dir.is_relative_to(self.root):
            raise CheckpointError("the checkpoint store must be outside the project folder")
        if not (self.git_dir / "HEAD").exists():
            self.git_dir.mkdir(parents=True, exist_ok=True)
            self._git("init", "--quiet")
        info = self.git_dir / "info"
        info.mkdir(exist_ok=True)
        (info / "exclude").write_text("\n".join(EXCLUDED) + "\n", encoding="utf-8")
        # Store bytes exactly as they are, whatever the project's .gitattributes says.
        (info / "attributes").write_text("* -text -filter -ident\n", encoding="utf-8")

    def _git(self, *args: str) -> str:
        # Ignore the user's git settings (hooks, signing, line-ending conversion).
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        env.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1")
        command = ["git", f"--git-dir={self.git_dir}", f"--work-tree={self.root}"]
        for setting in ("user.name=MyHarness", "user.email=harness@localhost",
                        "core.autocrlf=false", "core.longpaths=true", "core.quotepath=false"):
            command += ["-c", setting]
        try:
            done = subprocess.run(
                [*command, *args], cwd=self.root, env=env, capture_output=True,
                encoding="utf-8", errors="replace", timeout=120, check=False,
            )
        except (OSError, subprocess.TimeoutExpired) as e:
            raise CheckpointError(f"git failed: {e}") from e
        if done.returncode != 0:
            raise CheckpointError(f"git {args[0]} failed: {done.stderr.strip()[:300]}")
        return done.stdout

    def save(self, label: str) -> str:
        """Save the current files and return the checkpoint id."""
        self._git("add", "--all")
        self._git("commit", "--quiet", "--allow-empty", "--no-verify", "-m", label[:100] or "save")
        return self._git("rev-parse", "--short", "HEAD").strip()

    def list(self) -> list[str]:
        """Newest first, one line each: id, time, label."""
        try:
            text = self._git("log", "--format=%h  %ad  %s", "--date=format:%d %b %H:%M:%S")
        except CheckpointError:
            return []  # nothing saved yet
        return text.splitlines()

    def _check_id(self, checkpoint: str) -> None:
        if not re.fullmatch(r"[0-9a-f]{4,40}", checkpoint):
            raise CheckpointError(f"'{checkpoint}' is not a checkpoint id")
        self._git("rev-parse", "--verify", "--quiet", f"{checkpoint}^{{commit}}")

    def changes(self, checkpoint: str) -> str:
        """What restoring would do: A = bring back, D = delete, M = revert."""
        self._check_id(checkpoint)
        self._git("add", "--all")
        return self._git("diff", "--cached", "--name-status", "--no-renames", "-R",
                         checkpoint).strip()

    def changed_since(self, checkpoint: str) -> list[str]:
        """Files added (A), deleted (D) or modified (M) since the checkpoint."""
        self._check_id(checkpoint)
        self._git("add", "--all")
        return self._git("diff", "--cached", "--name-status", "--no-renames",
                         checkpoint).splitlines()

    def diff_since(self, checkpoint: str) -> str:
        """The text of every change since the checkpoint."""
        self._check_id(checkpoint)
        self._git("add", "--all")
        return self._git("diff", "--cached", "--no-renames", "--no-ext-diff", checkpoint)

    def restore(self, checkpoint: str) -> str:
        """Restore the files. Returns the id of a checkpoint that reverses the restore."""
        self._check_id(checkpoint)
        safety = self.save(f"before restoring {checkpoint}")
        self._git("read-tree", "--reset", "-u", checkpoint)
        return safety
