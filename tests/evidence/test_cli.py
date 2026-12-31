import contextlib
import io
import shutil
import subprocess

from control_plane.evidence.cli import ACCEPTED, REFUSED, WRONG_USE, main
from control_plane.evidence.errors import Notice, Reason
from control_plane.evidence.ledger import Kind
from tests.evidence.ledger_support import ENTRIES, LedgerTest, refused_run
from tests.evidence.repository_support import ROOT, Repository, run_python

CLI = "control_plane/evidence/cli.py"
RECORD_RUN = "tests/evidence/record_run.py"
ESCAPE = chr(27)


class CommandLineTest(LedgerTest):
    def run_cli(self, *arguments) -> tuple[int, str]:
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            try:
                code = main([str(a) for a in arguments])
            except SystemExit as stop:
                code = stop.code
        return code, out.getvalue()

    def verify_ledger(self, *more) -> tuple[int, str]:
        return self.run_cli(
            "verify-ledger", "--ledger", self.place, "--public-key", self.public_key, *more
        )

    def show_head(self) -> str:
        code, out = self.run_cli(
            "show-head", "--ledger", self.place, "--public-key", self.public_key
        )
        self.assertEqual(ACCEPTED, code, out)
        return out.strip()

    def test_good_ledger(self):
        code, out = self.verify_ledger("--known-head", self.show_head())
        self.assertEqual(ACCEPTED, code, out)
        self.assertIn(f"{ENTRIES} entries", out)

    def test_changed_ledger(self):
        self.write_lines(
            [line.replace(b"run-3", b"run-8") for line in self.lines()]
        )
        code, out = self.verify_ledger()
        self.assertEqual(REFUSED, code)
        self.assertIn(f"refused: {Reason.HASH_MISMATCH} at entry 3", out)

    def test_old_ledger_and_known_head(self):
        old = self.folder / "old"
        shutil.copytree(self.place, old)
        self.ledger.append(Kind.RUN_REFUSED, refused_run(9))
        known = self.show_head()
        self.place = old
        self.assertEqual(ACCEPTED, self.verify_ledger()[0])
        code, out = self.verify_ledger("--known-head", known)
        self.assertEqual(REFUSED, code)
        self.assertIn(Reason.OLDER_THAN_KNOWN_HEAD, out)

    def test_missing_ledger(self):
        shutil.rmtree(self.place)
        code, out = self.verify_ledger()
        self.assertEqual(REFUSED, code)
        self.assertIn(Reason.LEDGER_MISSING, out)

    def test_files_that_cannot_be_read(self):
        ledger = self.place
        self.place = self.public_key  # a file, not a folder
        self.assert_cannot_be_read()
        self.place = ledger
        self.head_file.chmod(0)
        self.assert_cannot_be_read()

    def assert_cannot_be_read(self) -> None:
        code, out = self.verify_ledger()
        self.assertEqual(REFUSED, code)
        self.assertIn(f"refused: {Reason.CANNOT_READ}", out)
        self.assertNotIn(str(self.folder), out)

    def test_shows_notices(self):
        self.clock.now = self.clock.now.replace(year=2000)
        self.ledger.append(Kind.RUN_REFUSED, refused_run(9))
        code, out = self.verify_ledger()
        self.assertEqual(ACCEPTED, code)
        self.assertIn(Notice.CLOCK_WENT_BACK, out)

    def test_wrong_use(self):
        manifest = ["verify-manifest", "--repository", ROOT, "--public-key"]
        cases = [
            [],
            ["unknown"],
            ["verify-ledger"],
            ["verify-ledger", "--ledger", self.place, "--public-key", "missing"],
            [*manifest, self.public_key, "--manifest", "missing"],
        ]
        for arguments in cases:
            with self.subTest(arguments):
                self.assertEqual(WRONG_USE, self.run_cli(*arguments)[0])
        for head in ("", "5", "x:" + "0" * 64, "5:0", "-1:" + "0" * 64):
            with self.subTest(head):
                self.assertEqual(
                    WRONG_USE, self.verify_ledger(f"--known-head={head}")[0]
                )

    def test_never_prints_control_characters_from_a_file(self):
        entries = self.entries()
        entries[1][f"{ESCAPE}[31mred"] = 1
        self.write_entries(entries)
        code, out = self.verify_ledger()
        self.assertEqual(REFUSED, code)
        self.assertIn(Reason.FIELD_UNKNOWN, out)
        self.assertNotIn(ESCAPE, out)

    def test_second_operator(self):
        """Another clone and the public key, nothing else."""
        first = Repository.with_code(self.folder / "first")
        manifest = self.folder / "manifest.json"
        result = run_python(
            first.folder / RECORD_RUN, self.place, self.key, manifest, cwd=self.folder
        )
        self.assertEqual(0, result.returncode, result.stdout + result.stderr)
        clone = self.folder / "clone"
        subprocess.run(["git", "clone", "-q", first.folder, clone], check=True)
        self.key.unlink()
        arguments = (
            "verify-manifest", "--manifest", manifest,
            "--public-key", self.public_key, "--repository", clone,
        )
        result = run_python(clone / CLI, *arguments, cwd=self.folder)
        self.assertEqual(ACCEPTED, result.returncode, result.stdout + result.stderr)
        self.assertIn(first.head(), result.stdout)
        manifest.write_bytes(manifest.read_bytes().replace(b"operator-1", b"operator-2"))
        code, out = self.run_cli(*arguments)
        self.assertEqual(REFUSED, code)
        self.assertIn(Reason.SIGNATURE_INVALID, out)
