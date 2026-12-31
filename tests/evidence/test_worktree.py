import os
import shutil
import subprocess
import sys
from pathlib import Path
from unittest import mock

from control_plane.evidence import worktree
from control_plane.evidence.errors import Reason
from control_plane.evidence.worktree import (
    inspect,
    inspect_running_code,
    tree_of_commit,
)
from tests.evidence.repository_support import (
    CODE,
    CODE_FILE,
    OTHER_FILE,
    ROOT,
    SHA1,
    SHA256,
    Repository,
    run_python,
)
from tests.evidence.support import EvidenceTest

NEW_CODE = "control_plane/new.py"
CHILD = "tests/evidence/tree_child.py"
CLEAN = "clean"


class TreeTest(EvidenceTest):
    def setUp(self) -> None:
        super().setUp()
        self.repository = Repository.with_code(self.folder / "repository")

    def assert_dirty(self, reason: Reason, path: str) -> None:
        findings = inspect(self.repository.folder).findings
        self.assertIn((reason, path), findings)
        self.seen.append(reason)

    def assert_clean(self) -> None:
        self.assertEqual((), inspect(self.repository.folder).findings)

    # Honest cases

    def test_clean(self):
        for object_format in (SHA1, SHA256):
            with self.subTest(object_format):
                repository = Repository.with_code(
                    self.folder / object_format, object_format
                )
                state = inspect(repository.folder / CODE)
                self.assertTrue(state.clean, state.findings)
                self.assertEqual(repository.folder, state.root)
                self.assertEqual(repository.head(), state.commit)
                self.assertEqual(repository.tree(), state.tree)

    def test_ignored_file_outside_the_code(self):
        self.repository.write(".git/info/exclude", ".DS_Store\n")
        self.repository.write(".DS_Store", "")
        self.repository.write("tests/.DS_Store", "")
        self.assert_clean()

    def test_links_and_programs(self):
        self.repository.write("tool.sh", "").chmod(0o755)
        (self.repository.folder / "link").symlink_to("tool.sh")
        self.repository.commit()
        self.assert_clean()

    def test_names_that_are_hard_to_read(self):
        name = 'a "strange"\tname é.txt'
        self.repository.write(name, "")
        self.assert_dirty(Reason.UNTRACKED_FILE, name)
        self.repository.commit()
        self.assert_clean()

    # The table in section 5 of the plan

    def test_changed_file(self):
        for name in (CODE_FILE, OTHER_FILE):
            self.repository.change(name)
            self.assert_dirty(Reason.UNCOMMITTED_CHANGE, name)

    def test_staged_file(self):
        self.repository.change()
        self.repository.git("add", CODE_FILE)
        self.assert_dirty(Reason.UNCOMMITTED_CHANGE, CODE_FILE)

    def test_staged_and_put_back(self):
        before = (self.repository.folder / CODE_FILE).read_text()
        self.repository.change()
        self.repository.git("add", CODE_FILE)
        self.repository.write(CODE_FILE, before)
        self.assert_dirty(Reason.UNCOMMITTED_CHANGE, CODE_FILE)

    def test_removed_file(self):
        (self.repository.folder / CODE_FILE).unlink()
        self.assert_dirty(Reason.UNCOMMITTED_CHANGE, CODE_FILE)

    def test_new_file(self):
        self.repository.write(NEW_CODE, "")
        self.assert_dirty(Reason.UNTRACKED_FILE, NEW_CODE)

    def test_new_file_that_is_ignored(self):
        self.repository.write(".gitignore", "new.py\n")
        self.repository.commit()
        self.repository.write(NEW_CODE, "")
        self.assert_dirty(Reason.IGNORED_CODE, NEW_CODE)

    def test_new_file_that_is_excluded(self):
        self.repository.write(".git/info/exclude", "new.py\nhidden\n")
        self.repository.write(NEW_CODE, "")
        self.repository.write("control_plane/hidden/more.py", "")
        self.assert_dirty(Reason.IGNORED_CODE, NEW_CODE)
        self.assert_dirty(Reason.IGNORED_CODE, "control_plane/hidden/")

    def test_marked_assume_unchanged(self):
        self.repository.git("update-index", "--assume-unchanged", CODE_FILE)
        self.assert_dirty(Reason.ASSUME_UNCHANGED, CODE_FILE)
        self.repository.change()
        self.assert_dirty(Reason.ASSUME_UNCHANGED, CODE_FILE)

    def test_marked_skip_worktree(self):
        self.repository.git("update-index", "--skip-worktree", CODE_FILE)
        self.assert_dirty(Reason.SKIP_WORKTREE, CODE_FILE)
        self.repository.change()
        self.assert_dirty(Reason.SKIP_WORKTREE, CODE_FILE)

    # Five more ways to hide a change from git, found while building

    def test_hidden_by_a_filter(self):
        good = self.repository.folder / ".git" / "good"
        shutil.copy(self.repository.folder / CODE_FILE, good)
        self.repository.write(".git/info/attributes", f"{CODE_FILE} filter=hide\n")
        self.repository.git("config", "filter.hide.clean", f"cat '{good}'")
        self.repository.change()
        self.assert_hidden_change_is_seen()

    def test_hidden_by_file_mode_setting(self):
        self.repository.git("config", "core.fileMode", "false")
        (self.repository.folder / CODE_FILE).chmod(0o755)
        self.assert_hidden_change_is_seen()

    def test_hidden_by_time_and_size(self):
        path = self.repository.folder / CODE_FILE
        old = path.stat().st_mtime_ns - 10**10
        os.utime(path, ns=(old, old))
        self.repository.git("config", "core.trustctime", "false")
        self.repository.git("status")
        path.write_text(path.read_text().replace("sorted", "shaken", 1))
        os.utime(path, ns=(old, old))
        self.assert_hidden_change_is_seen()

    def test_hidden_by_a_replaced_commit(self):
        good = self.repository.head()
        self.repository.change()
        changed = self.repository.commit()
        self.repository.git("reset", "-q", "--soft", good)
        self.repository.git("replace", good, changed)
        self.assertEqual("", self.git_status())
        self.assert_dirty(Reason.UNCOMMITTED_CHANGE, CODE_FILE)

    def test_hidden_by_another_worktree(self):
        other = Repository.with_code(self.folder / "other")
        self.repository.git("config", "core.worktree", str(other.folder))
        self.repository.change()
        self.assertEqual("", self.git_status())
        self.assert_running_code(Reason.CODE_NOT_IN_COMMIT)

    def git_status(self) -> str:
        return self.repository.git(
            "status", "--porcelain", "--untracked-files=all", "--ignored=matching"
        )

    def assert_hidden_change_is_seen(self) -> None:
        self.assertEqual("", self.git_status(), "git was expected to miss this")
        self.assert_dirty(Reason.CONTENT_DIFFERS, CODE_FILE)

    # Nothing to compare with

    def test_no_repository(self):
        self.assert_refused(Reason.NO_REPOSITORY, inspect, self.folder)

    def test_no_commit(self):
        empty = Repository(self.folder / "empty")
        self.assert_refused(Reason.NO_COMMIT, inspect, empty.folder)

    def test_repository_that_git_cannot_read(self):
        self.repository.write(".git/index", "broken")
        self.assert_refused(
            Reason.NO_REPOSITORY, inspect, self.repository.folder
        )

    # A caller that points the check elsewhere

    def test_git_variables_are_ignored(self):
        clean = Repository.with_code(self.folder / "clean")
        self.repository.change()
        variables = {
            "GIT_DIR": str(clean.folder / ".git"),
            "GIT_WORK_TREE": str(clean.folder),
            "GIT_INDEX_FILE": str(clean.folder / ".git" / "index"),
        }
        with mock.patch.dict(os.environ, variables):
            self.assert_dirty(Reason.UNCOMMITTED_CHANGE, CODE_FILE)

    def test_file_monitor_is_not_asked(self):
        self.repository.git("config", "core.fsmonitor", "touch asked; false")
        self.assert_clean()
        self.assertFalse((self.repository.folder / "asked").exists())

    # The code that is running

    def run_child(self, script: Path | None = None, *arguments, cwd: Path | None = None):
        script = script or self.repository.folder / CHILD
        result = run_python(script, *arguments, cwd=cwd or self.folder)
        self.assertEqual("", result.stderr)
        return result.stdout.splitlines()

    def assert_running_code(self, reason: Reason, *arguments, **options) -> None:
        first, *findings = self.run_child(*arguments, **options)
        self.assertNotIn(CLEAN, first)
        self.assertIn(reason, [line.split()[0] for line in findings])
        self.seen.append(reason)

    def test_running_code_is_clean(self):
        self.assertEqual([f"{CLEAN} {self.repository.head()}"], self.run_child())

    def test_started_from_another_clean_repository(self):
        clean = Repository.with_code(self.folder / "clean")
        self.repository.change()
        self.assert_running_code(Reason.UNCOMMITTED_CHANGE, cwd=clean.folder)

    def test_code_in_an_ignored_folder_of_a_clean_repository(self):
        self.repository.write(".git/info/exclude", "/copy/\n")
        copy = self.repository.folder / "copy"
        copy.mkdir()
        for name in (CODE, "tests"):
            shutil.copytree(self.repository.folder / name, copy / name)
        self.assert_clean()
        self.assert_running_code(Reason.CODE_NOT_IN_COMMIT, copy / CHILD)

    def test_script_from_outside_uses_the_clean_code(self):
        script = self.folder / "outside.py"
        shutil.copy(self.repository.folder / CHILD, script)
        self.assert_running_code(
            Reason.CODE_NOT_IN_COMMIT, script, self.repository.folder
        )

    def test_code_from_the_command_line(self):
        code = (self.repository.folder / CHILD).read_text()
        result = subprocess.run(
            [sys.executable, "-I", "-S", "-B", "-c", code, self.repository.folder],
            capture_output=True, text=True, cwd=self.folder,
        )
        self.assertIn(Reason.CODE_NOT_IN_COMMIT, result.stdout, result.stderr)
        self.assertNotIn(CLEAN, result.stdout)

    def test_asks_git_for_the_files_of_the_commit_once(self):
        with mock.patch.object(worktree, "_git", wraps=worktree._git) as git:
            worktree.inspect_running_code()
        self.assertEqual(1, sum("ls-tree" in call.args for call in git.call_args_list))

    def test_this_repository(self):
        self.assertEqual(ROOT, inspect_running_code().root)

    # For the verifier

    def test_tree_of_a_commit(self):
        commit = self.repository.head()
        self.assertEqual(
            self.repository.tree(), tree_of_commit(self.repository.folder, commit)
        )
        for unknown in ("0" * 40, "0" * 64, self.repository.tree(), commit[:12], "HEAD"):
            self.assert_refused(
                Reason.COMMIT_UNKNOWN,
                tree_of_commit, self.repository.folder, unknown,
            )
        self.assert_refused(
            Reason.NO_REPOSITORY, tree_of_commit, self.folder, commit
        )
