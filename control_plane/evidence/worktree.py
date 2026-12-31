"""Is the running code exactly what a commit says?

`git status` alone is not enough: a file can be ignored, marked, filtered or dated so that
git does not report a change. So the files are also compared with the commit directly.
"""

import hashlib
import os
import stat
import subprocess
import sys
import sysconfig
from pathlib import Path
from typing import NamedTuple

from control_plane.evidence.errors import Reason, Refusal

# An ignored file is harmless elsewhere, but in here it could be loaded.
CODE_FOLDERS = ("control_plane/", "schemas/")

_LINK = "120000"
_PROGRAM = "100755"
_FILE = "100644"
_HASHES = {40: hashlib.sha1, 64: hashlib.sha256}


class Finding(NamedTuple):
    """One thing that is not as committed."""

    reason: Reason
    path: str


class TreeState(NamedTuple):
    root: Path
    commit: str
    tree: str
    findings: tuple[Finding, ...]

    @property
    def clean(self) -> bool:
        return not self.findings


def inspect(folder: Path) -> TreeState:
    """The state of the repository that holds this folder."""
    return _inspect(folder)[0]


def _inspect(folder: Path) -> tuple[TreeState, set[bytes]]:
    """The state, and the paths of all files in the commit."""
    root = _root(folder)
    commit = _resolve(root, "HEAD^{commit}", Reason.NO_COMMIT)
    tree = _resolve(root, f"{commit}^{{tree}}", Reason.NO_COMMIT)
    findings = [*_from_status(root), *_from_marks(root)]
    seen = {finding.path for finding in findings}
    committed = _committed_files(root, commit)
    for path, (mode, object_id) in committed.items():
        name = _shown(path)
        if name not in seen and not _is_as_committed(root, path, mode, object_id):
            findings.append(Finding(Reason.CONTENT_DIFFERS, name))
    return TreeState(root, commit, tree, tuple(findings)), set(committed)


def inspect_running_code() -> TreeState:
    """The state of the repository this module lies in, whatever the current folder is.

    Every loaded module that is not Python's own must be in the commit too. That includes
    the script that was started.
    """
    state, committed = _inspect(Path(__file__).resolve().parent)
    foreign = [
        Finding(Reason.CODE_NOT_IN_COMMIT, path.name)
        for path in _loaded_files()
        if not path.is_relative_to(state.root)
        or os.fsencode(path.relative_to(state.root)) not in committed
    ]
    return state._replace(findings=state.findings + tuple(foreign))


def tree_of_commit(repository: Path, commit: str) -> str:
    """The hash of the files of a commit that must exist in this repository."""
    root = _root(repository)
    found = _resolve(root, f"{commit}^{{commit}}", Reason.COMMIT_UNKNOWN)
    if found != commit:
        raise Refusal(Reason.COMMIT_UNKNOWN, "not a full commit hash")
    return _resolve(root, f"{commit}^{{tree}}", Reason.COMMIT_UNKNOWN)


def _root(folder: Path) -> Path:
    result = _git(folder, "rev-parse", "--show-toplevel")
    if result.returncode != 0:
        raise Refusal(Reason.NO_REPOSITORY, "not in a git repository that can be read")
    return Path(os.fsdecode(result.stdout.removesuffix(b"\n"))).resolve()


def _resolve(root: Path, name: str, reason: Reason) -> str:
    result = _git(root, "rev-parse", "--verify", "--quiet", "--end-of-options", name)
    if result.returncode != 0:
        raise Refusal(reason, "git does not find it")
    return result.stdout.decode("ascii").strip()


def _from_status(root: Path) -> list[Finding]:
    lines = _records(
        root, "status", "--porcelain=v1", "-z", "--no-renames",
        "--untracked-files=all", "--ignored=matching",
    )
    findings = []
    for line in lines:
        state, name = line[:2], _shown(line[3:])
        if state == b"??":
            findings.append(Finding(Reason.UNTRACKED_FILE, name))
        elif state != b"!!":
            findings.append(Finding(Reason.UNCOMMITTED_CHANGE, name))
        elif name.startswith(CODE_FOLDERS):
            findings.append(Finding(Reason.IGNORED_CODE, name))
    return findings


def _from_marks(root: Path) -> list[Finding]:
    """Files that git was told not to look at."""
    findings = []
    for line in _records(root, "ls-files", "-v", "-z"):
        mark, name = line[:1], _shown(line[2:])
        if mark.islower():
            findings.append(Finding(Reason.ASSUME_UNCHANGED, name))
        if mark.upper() == b"S":
            findings.append(Finding(Reason.SKIP_WORKTREE, name))
    return findings


def _committed_files(root: Path, commit: str) -> dict[bytes, tuple[str, str]]:
    """Path to mode and object id, for every file of the commit."""
    files = {}
    for line in _records(root, "ls-tree", "-r", "-z", "--full-tree", commit):
        about, path = line.split(b"\t", 1)
        mode, _, object_id = about.decode("ascii").split(" ")
        files[path] = (mode, object_id)
    return files


def _is_as_committed(root: Path, path: bytes, mode: str, object_id: str) -> bool:
    file = os.path.join(os.fsencode(root), path)
    try:
        status = os.lstat(file)
        if stat.S_ISLNK(status.st_mode):
            found_mode, data = _LINK, os.readlink(file)
        elif stat.S_ISREG(status.st_mode):
            found_mode = _PROGRAM if status.st_mode & stat.S_IXUSR else _FILE
            data = Path(os.fsdecode(file)).read_bytes()
        else:
            return False
    except OSError:
        return False
    blob = _HASHES[len(object_id)](b"blob %d\0" % len(data) + data)
    return found_mode == mode and blob.hexdigest() == object_id


def _loaded_files() -> list[Path]:
    """The file of every loaded module that is not part of Python itself."""
    own = [Path(sysconfig.get_path(n)).resolve() for n in ("stdlib", "platstdlib")]
    files = []
    for name, module in list(sys.modules.items()):
        file = getattr(module, "__file__", None)
        if file:
            path = Path(file).resolve()
            is_own = any(path.is_relative_to(folder) for folder in own)
            if not is_own or "site-packages" in path.parts:
                files.append(path)
        elif name == "__main__":
            files.append(Path("/code from the command line"))
    return files


def _records(root: Path, *arguments: str) -> list[bytes]:
    result = _git(root, *arguments)
    if result.returncode != 0:
        raise Refusal(Reason.NO_REPOSITORY, f"git {arguments[0]} failed")
    return result.stdout.split(b"\0")[:-1]


def _git(folder: Path, *arguments: str) -> subprocess.CompletedProcess:
    # The caller's variables could point git at another repository.
    environment = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    environment |= {
        "GIT_NO_LAZY_FETCH": "1",
        "GIT_NO_REPLACE_OBJECTS": "1",
        "GIT_OPTIONAL_LOCKS": "0",
    }
    return subprocess.run(
        ["git", "-C", str(folder), "-c", "core.fsmonitor=false", *arguments],
        capture_output=True, env=environment,
    )


def _shown(path: bytes) -> str:
    return path.decode("utf-8", "backslashreplace")
