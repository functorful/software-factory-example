"""Throwaway git repositories, some with a copy of the evidence code."""

import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CODE = "control_plane"
CODE_FILE = "control_plane/evidence/canonical.py"
OTHER_FILE = "README.md"
SHA1 = "sha1"
SHA256 = "sha256"


class Repository:
    def __init__(self, folder: Path, object_format: str = SHA1) -> None:
        self.folder = folder
        folder.mkdir(parents=True)
        self.git("init", "-q", f"--object-format={object_format}")
        self.git("config", "user.name", "test")
        self.git("config", "user.email", "test@example.invalid")

    @classmethod
    def with_code(cls, folder: Path, object_format: str = SHA1) -> "Repository":
        """One commit with the code and tests of this repository as they are now."""
        repository = cls(folder, object_format)
        for name in (CODE, "schemas", "tests"):
            if (ROOT / name).exists():
                shutil.copytree(
                    ROOT / name,
                    folder / name,
                    ignore=shutil.ignore_patterns("__pycache__", ".DS_Store"),
                )
        repository.write(OTHER_FILE, "a scratch repository\n")
        repository.commit()
        return repository

    def git(self, *arguments: str) -> str:
        environment = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        environment |= {"GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}
        return subprocess.run(
            ["git", "-C", str(self.folder), *arguments],
            check=True, capture_output=True, text=True, env=environment,
        ).stdout.strip()

    def write(self, name: str, text: str) -> Path:
        path = self.folder / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        return path

    def change(self, name: str = CODE_FILE) -> None:
        with open(self.folder / name, "a") as file:
            file.write(" ")

    def commit(self) -> str:
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "test")
        return self.head()

    def head(self) -> str:
        return self.git("rev-parse", "HEAD")

    def tree(self) -> str:
        return self.git("rev-parse", "HEAD^{tree}")


def run_python(script: Path, *arguments, cwd: Path, environment=None):
    """Runs a script the way the control plane runs."""
    return subprocess.run(
        [sys.executable, "-I", "-S", "-B", str(script), *map(str, arguments)],
        cwd=cwd, capture_output=True, text=True,
        env={**os.environ, **(environment or {})},
    )
