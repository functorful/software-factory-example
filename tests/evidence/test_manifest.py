import copy
import shutil
import subprocess
from collections.abc import Iterator
from unittest import mock

from control_plane.evidence import manifest, names
from control_plane.evidence.canonical import canonical, parse
from control_plane.evidence.errors import Reason
from control_plane.evidence.fields import NOT_APPLICABLE
from control_plane.evidence.ledger import (
    LEDGER_FILE,
    FirewallRule,
    Kind,
    Ledger,
    verify_ledger,
)
from control_plane.evidence.manifest import (
    CLEAN,
    DIRTY,
    FORMAT,
    NO_CELL,
    SANDBOX,
    Run,
    RunKind,
    start_run,
    verify_manifest,
)
from control_plane.evidence.signing import CONTENT, Purpose, seal
from control_plane.evidence.worktree import TreeState
from tests.cells.samples import CELL_BODIES
from tests.evidence.record_run import CONDITIONS, MACHINE, RESULTS_SHA256, RUN
from tests.evidence.repository_support import CODE_FILE, Repository, run_python
from tests.evidence.support import EvidenceTest, make_key, public

RECORD_RUN = "tests/evidence/record_run.py"
CHANGED = "changed"


class ManifestTest(EvidenceTest):
    def setUp(self) -> None:
        super().setUp()
        self.key = make_key(self.folder)
        self.public_key = public(self.key)
        self.place = self.folder / "ledger"
        self.manifest = self.folder / "manifest.json"
        self.repository = Repository.with_code(self.folder / "repository")

    def record_run(self, command: str = "", script=None, cwd=None, **environment):
        """A run in a program of its own, with the code of the scratch repository."""
        return run_python(
            script or self.repository.folder / RECORD_RUN,
            self.place, self.key, self.manifest, *([command] if command else []),
            cwd=cwd or self.repository.folder, environment=environment,
        )

    def verify(self, data: bytes, repository: Repository | None = None):
        repository = repository or self.repository
        return verify_manifest(data, self.public_key, repository.folder)

    def entries(self) -> list[dict]:
        lines = (self.place / LEDGER_FILE).read_bytes().splitlines()
        return [parse(line) for line in lines]

    def content(self) -> dict:
        """What an honest manifest for this repository says, made by the test."""
        return {
            names.FORMAT: FORMAT,
            names.RUN_ID: RUN,
            names.KIND: RunKind.EVALUATION,
            names.STARTED: "2026-01-01T00:00:00.000000Z",
            names.ENDED: "2026-01-01T00:00:01.000000Z",
            names.FACTORY_SETUP: {
                names.COMMIT: self.repository.head(),
                names.TREE: self.repository.tree(),
                names.STATE: CLEAN,
            },
            **copy.deepcopy(CONDITIONS),
            names.SANDBOX: {name: {NOT_APPLICABLE: NO_CELL} for name in SANDBOX},
            names.RESULTS_SHA256: RESULTS_SHA256,
            names.LEDGER_HEAD: {names.LEDGER: "0" * 32, names.SEQ: 0, names.HASH: "0" * 64},
        }

    def seal(self, content: dict) -> bytes:
        return seal(content, self.key, Purpose.RUN_MANIFEST)


class SignerTest(ManifestTest):
    def assert_run_refused(self, reason: Reason, *arguments, **options) -> None:
        result = self.record_run(*arguments, **options)
        self.assertEqual(1, result.returncode, result.stdout + result.stderr)
        self.assertIn(f"refused: {reason}", result.stdout)
        self.assertFalse(self.manifest.exists())
        last = self.entries()[-1]
        self.assertEqual(Kind.RUN_REFUSED, last[names.KIND])
        self.assertIn(reason, [r[names.REASON] for r in last[names.BODY][names.REASONS]])
        verify_ledger(self.place, self.public_key)
        self.seen.append(reason)

    def test_clean_commit(self):
        result = self.record_run()
        self.assertEqual(0, result.returncode, result.stdout + result.stderr)
        content = self.verify(self.manifest.read_bytes())
        self.assertEqual(self.repository.head(), content[names.FACTORY_SETUP][names.COMMIT])
        opened, recorded = self.entries()
        self.assertEqual(Kind.RUN_MANIFEST, recorded[names.KIND])
        self.assertEqual(
            parse(self.manifest.read_bytes()), recorded[names.BODY][names.MANIFEST]
        )
        self.assertEqual(opened[names.HASH], content[names.LEDGER_HEAD][names.HASH])

    def test_dirty_before_the_run(self):
        self.repository.change()
        self.assert_run_refused(Reason.UNCOMMITTED_CHANGE)

    def test_code_without_a_repository_or_commit(self):
        git_folder = self.repository.folder / ".git"
        shutil.rmtree(git_folder)
        self.assert_run_refused(Reason.NO_REPOSITORY)
        self.repository.git("init", "-q")
        self.assert_run_refused(Reason.NO_COMMIT)

    def test_repository_removed_during_the_run(self):
        self.assert_run_refused(Reason.NO_REPOSITORY, "rm -rf .git")

    def test_file_changed_during_the_run(self):
        self.assert_run_refused(Reason.UNCOMMITTED_CHANGE, f"echo >> {CODE_FILE}")

    def test_commit_during_the_run(self):
        self.assert_run_refused(
            Reason.COMMIT_CHANGED, "git commit -q --no-gpg-sign --allow-empty -m later"
        )

    def test_started_from_another_clean_repository(self):
        clean = Repository.with_code(self.folder / "clean")
        self.repository.change()
        self.assert_run_refused(Reason.UNCOMMITTED_CHANGE, cwd=clean.folder)

    def test_git_variables_point_to_a_clean_repository(self):
        clean = Repository.with_code(self.folder / "clean")
        self.repository.change()
        self.assert_run_refused(
            Reason.UNCOMMITTED_CHANGE,
            GIT_DIR=str(clean.folder / ".git"),
            GIT_WORK_TREE=str(clean.folder),
        )

    def test_run_id_that_is_no_label(self):
        """Refused as such before the run, and not in the place of another reason."""
        ledger = Ledger.create(self.place, self.key, self.public_key, MACHINE)
        with mock.patch.object(manifest, "inspect_running_code") as inspect:
            refusal = self.assert_refused(
                Reason.FIELD_INVALID, start_run, ledger, "Run 1", RunKind.RUN
            )
        self.assertIn(names.RUN_ID, refusal.detail)
        inspect.assert_not_called()

    def test_key_that_is_not_the_one_of_the_ledger(self):
        """Refused before the ledger records a manifest that nobody can check."""
        Ledger.create(self.place, self.key, self.public_key, MACHINE)
        other_key = make_key(self.folder, "other")
        ledger = Ledger.open(self.place, other_key, self.public_key)
        before, state = self.entries(), self.clean()
        with (
            mock.patch.object(manifest, "inspect_running_code", return_value=state),
            mock.patch.object(ledger, "append", wraps=ledger.append) as append,
        ):
            run = start_run(ledger, RUN, RunKind.RUN)
            self.assert_refused(
                Reason.SIGNATURE_INVALID, run.finish, CONDITIONS, RESULTS_SHA256
            )
        append.assert_not_called()
        self.assertEqual(before, self.entries())

    def clean(self) -> TreeState:
        return TreeState(
            self.repository.folder, self.repository.head(), self.repository.tree(), ()
        )

    def test_file_with_a_name_of_spaces(self):
        self.repository.write(" ", "")
        self.assert_run_refused(Reason.UNTRACKED_FILE)

    def test_missing_field(self):
        """Each condition in turn."""
        ledger = Ledger.create(self.place, self.key, self.public_key, MACHINE)
        without = [{k: v for k, v in CONDITIONS.items() if k != n} for n in CONDITIONS]
        with mock.patch.object(
            manifest, "inspect_running_code", return_value=self.clean()
        ):
            for conditions in without:
                run = start_run(ledger, RUN, RunKind.RUN)
                self.assert_refused(
                    Reason.FIELD_MISSING, run.finish, conditions, RESULTS_SHA256
                )
                self.assertEqual(Kind.RUN_REFUSED, self.entries()[-1][names.KIND])
            run = start_run(ledger, RUN, RunKind.RUN)
            self.verify(run.finish(CONDITIONS, RESULTS_SHA256))


class SandboxTest(ManifestTest):
    """The sandbox comes from the cells in the ledger, and never from whoever signs."""

    def setUp(self) -> None:
        super().setUp()
        self.ledger = Ledger.create(self.place, self.key, self.public_key, MACHINE)
        state = TreeState(
            self.repository.folder, self.repository.head(), self.repository.tree(), ()
        )
        inspecting = mock.patch.object(manifest, "inspect_running_code", return_value=state)
        inspecting.start()
        self.addCleanup(inspecting.stop)

    def cell(self, run_id: str = "", **changes) -> None:
        body = {**CELL_BODIES[Kind.CELL_STARTED], **changes}
        attribution = {names.RUN_ID: run_id} if run_id else {}
        self.ledger.append(Kind.CELL_STARTED, body, attribution)

    def sandbox(self, run: Run) -> dict:
        return self.verify(run.finish(CONDITIONS, RESULTS_SHA256))[names.SANDBOX]

    def start(self) -> Run:
        return start_run(self.ledger, RUN, RunKind.RUN)

    def real(self, **changes) -> dict:
        return {name: CELL_BODIES[Kind.CELL_STARTED][name] for name in SANDBOX} | changes

    def assert_not_signed(self, reason: Reason, run: Run, conditions=CONDITIONS) -> None:
        self.assert_refused(reason, run.finish, conditions, RESULTS_SHA256)
        last = self.entries()[-1]
        self.assertEqual(Kind.RUN_REFUSED, last[names.KIND])
        self.assertEqual(reason, last[names.BODY][names.REASONS][0][names.REASON])

    def test_values_of_the_cells(self):
        run = self.start()
        self.cell(RUN)
        self.cell()
        self.assertEqual(self.real(), self.sandbox(run))

    def test_no_cell(self):
        self.assertEqual(
            {name: {NOT_APPLICABLE: NO_CELL} for name in SANDBOX}, self.sandbox(self.start())
        )

    def test_cells_of_others(self):
        """One from before the run, and one of another run at the same time."""
        other = {names.IMAGE_DIGEST: "sha256:" + "1" * 64}
        self.cell(**other)
        run = self.start()
        self.cell("run-2", **other)
        self.assertEqual({NOT_APPLICABLE: NO_CELL}, self.sandbox(run)[names.IMAGE_DIGEST])
        run = self.start()
        self.cell("run-2", **other)
        self.cell(RUN)
        self.assertEqual(self.real(), self.sandbox(run))

    def test_cells_that_differ(self):
        for name, value in (
            (names.RUNTIME, {names.NAME: "a-runtime", names.VERSION: "2.0"}),
            (names.IMAGE_DIGEST, "sha256:" + "1" * 64),
            (names.NETWORK_POLICY_SHA256, "1" * 64),
        ):
            run = self.start()
            self.cell(RUN)
            self.cell(**{name: value})
            self.assert_not_signed(Reason.SANDBOXES_DIFFER, run)

    def test_a_cell_without_the_firewall_rule(self):
        """Then its network was not what the policy says. Only a test can start one."""
        run = self.start()
        self.cell(RUN)
        self.cell(RUN, **{names.FIREWALL_RULE: str(FirewallRule.MISSING)})
        self.assert_not_signed(Reason.FIREWALL_RULE_MISSING, run)

    def test_nobody_else_says_what_the_sandbox_was(self):
        run = self.start()
        self.cell(RUN)
        claimed = {**CONDITIONS, names.SANDBOX: self.real()}
        self.assert_not_signed(Reason.FIELD_UNKNOWN, run, claimed)

    def test_the_head_is_the_last_entry_that_was_looked_at(self):
        run = self.start()
        self.cell(RUN)
        last = self.entries()[-1]
        head = self.verify(run.finish(CONDITIONS, RESULTS_SHA256))[names.LEDGER_HEAD]
        self.assertEqual(
            (last[names.SEQ], last[names.HASH]), (head[names.SEQ], head[names.HASH])
        )


class VerifierTest(ManifestTest):
    def assert_verifier_refuses(self, reason: Reason, content: dict) -> None:
        self.assert_refused(reason, self.verify, self.seal(content))

    def test_honest_manifest(self):
        self.assertEqual(self.content(), self.verify(self.seal(self.content())))

    def test_second_operator_with_a_fresh_clone(self):
        clone = self.folder / "clone"
        subprocess.run(
            ["git", "clone", "-q", self.repository.folder, clone], check=True
        )
        sealed = self.seal(self.content())
        self.key.unlink()
        verify_manifest(sealed, self.public_key, clone)

    def test_says_dirty_with_a_good_signature(self):
        content = self.content()
        content[names.FACTORY_SETUP][names.STATE] = DIRTY
        self.assert_verifier_refuses(Reason.TREE_NOT_CLEAN, content)

    def test_commit_that_does_not_exist(self):
        content = self.content()
        content[names.FACTORY_SETUP][names.COMMIT] = "0" * 40
        self.assert_verifier_refuses(Reason.COMMIT_UNKNOWN, content)

    def test_commit_with_the_tree_of_another(self):
        content = self.content()
        self.repository.change()
        self.repository.commit()
        content[names.FACTORY_SETUP][names.TREE] = self.repository.tree()
        self.assert_verifier_refuses(Reason.TREE_HASH_WRONG, content)

    def test_any_field_changed_or_removed_after_signing(self):
        document = parse(self.seal(self.content()))
        tried = 0
        for change in (self.set_other_value, self.remove):
            for path in self.paths(document[CONTENT]):
                attacked = copy.deepcopy(document)
                change(attacked[CONTENT], path)
                with self.subTest(change=change.__name__, path=path):
                    self.assert_refused(
                        Reason.SIGNATURE_INVALID, self.verify, canonical(attacked)
                    )
                tried += 1
        self.assertGreater(tried, 50)

    def test_part_of_the_sandbox_missing(self):
        for name in SANDBOX:
            content = self.content()
            del content[names.SANDBOX][name]
            self.assert_verifier_refuses(Reason.FIELD_MISSING, content)

    def test_signed_as_a_ledger_head(self):
        sealed = seal(self.content(), self.key, Purpose.LEDGER_HEAD)
        self.assert_refused(Reason.SIGNATURE_INVALID, self.verify, sealed)

    def test_field_missing_or_wrong_with_a_good_signature(self):
        cases = [
            (Reason.FIELD_INVALID, [names.MACHINE], "somebodys-laptop.local"),
            (Reason.FIELD_INVALID, [names.OPERATOR], "somebody"),
            (Reason.FIELD_INVALID, [names.MODELS], []),
            (Reason.FIELD_INVALID, [names.MODELS], {NOT_APPLICABLE: ""}),
            (Reason.FIELD_INVALID, [names.FORMAT], "factory-run-manifest/2"),
            (Reason.FIELD_INVALID, [names.FACTORY_SETUP, names.COMMIT], "--help"),
            (Reason.FIELD_UNKNOWN, ["host_name"], "x"),
        ]
        for reason, path, value in cases:
            with self.subTest(path=path):
                content = self.content()
                self.place_of(content, path)[path[-1]] = value
                self.assert_verifier_refuses(reason, content)
        for path in self.paths(self.content()):
            with self.subTest(missing=path):
                content = self.content()
                self.remove(content, path)
                self.assertIn(
                    self.assert_refused_any(self.seal(content)),
                    (Reason.FIELD_MISSING, Reason.FIELD_INVALID),
                )

    def test_models_that_were_used(self):
        content = self.content()
        content[names.MODELS] = [
            {
                names.ROLE_CLASS: "builder",
                names.TIER: "T2",
                names.MODEL: "a-model",
                names.EFFORT: "medium",
            }
        ]
        content[names.HARNESS] = {names.NAME: "an-agent", names.VERSION: "1.0"}
        self.verify(self.seal(content))

    def assert_refused_any(self, data: bytes) -> Reason:
        with self.assertRaises(manifest.Refusal) as caught:
            self.verify(data)
        return caught.exception.reason

    # Walking through a manifest

    @classmethod
    def paths(cls, value: dict, above: tuple = ()) -> Iterator[tuple]:
        for name, item in value.items():
            yield (*above, name)
            if isinstance(item, dict):
                yield from cls.paths(item, (*above, name))

    @staticmethod
    def place_of(content: dict, path) -> dict:
        for name in path[:-1]:
            content = content[name]
        return content

    @classmethod
    def set_other_value(cls, content: dict, path) -> None:
        cls.place_of(content, path)[path[-1]] = CHANGED

    @classmethod
    def remove(cls, content: dict, path) -> None:
        del cls.place_of(content, path)[path[-1]]
