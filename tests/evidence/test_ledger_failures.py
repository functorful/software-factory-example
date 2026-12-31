import hashlib
import itertools
import shutil
import signal
import subprocess
import sys
from pathlib import Path

from control_plane.evidence import names
from control_plane.evidence.errors import Notice, Reason, Refusal
from control_plane.evidence.ledger import (
    LEDGER_FILE,
    SET_ASIDE_PREFIX,
    Kind,
    Ledger,
    verify_ledger,
)
from tests.evidence import ledger_child
from tests.evidence.bad_disks import FullDisk, FullDiskThatKeepsTheRest, Moment
from tests.evidence.ledger_child import APPEND, CREATE
from tests.evidence.ledger_support import (
    ENTRIES,
    LedgerTest,
    refused_run,
)

LAST = ENTRIES - 1
STRAY = b'{"half an entry'


class RecoveryTest(LedgerTest):
    def add_stray(self, data: bytes = STRAY) -> None:
        with open(self.ledger_file, "ab") as file:
            file.write(data)

    def set_aside(self) -> list[bytes]:
        return [path.read_bytes() for path in self.place.glob(f"{SET_ASIDE_PREFIX}*")]

    def assert_recovered(self, stray: bytes) -> None:
        verify_ledger(self.place, self.public_key)
        entry = self.entries()[ENTRIES]
        self.assertEqual(Kind.LEDGER_RECOVERED, entry[names.KIND])
        self.assertEqual(
            {
                names.SET_ASIDE_SHA256: hashlib.sha256(stray).hexdigest(),
                names.SET_ASIDE_BYTES: len(stray),
            },
            entry[names.BODY],
        )
        self.assertEqual([stray], self.set_aside())

    def test_sets_aside_when_opened(self):
        before = self.lines()
        self.add_stray()
        self.open()
        self.assert_recovered(STRAY)
        self.assertEqual(before, self.lines()[:ENTRIES])

    def test_sets_aside_a_forged_entry(self):
        forged = self.with_new_hash(
            {
                **self.entries()[LAST],
                names.SEQ: ENTRIES,
                names.PREV: self.entries()[LAST][names.HASH],
            }
        )
        self.write_entries([*self.entries(), forged])
        stray = self.lines()[ENTRIES]
        self.assert_refused(
            Reason.ENTRIES_AFTER_HEAD, verify_ledger, self.place, self.public_key
        )
        self.open()
        self.assert_recovered(stray)

    def test_sets_aside_before_the_next_append(self):
        self.add_stray()
        head = self.ledger.append(Kind.RUN_REFUSED, refused_run(9))
        self.assert_recovered(STRAY)
        self.assertEqual(ENTRIES + 1, head.seq)

    def test_head_put_back_alone(self):
        """Signed entries must not pass for what a crash left behind."""
        old_head = self.head_file.read_bytes()
        for number in (7, 8):
            self.ledger.append(Kind.RUN_REFUSED, refused_run(number))
        self.head_file.write_bytes(old_head)
        lines = self.lines()
        damaged = [*lines[:ENTRIES], b"damaged\n", *lines[ENTRIES + 1 :]]
        for stray in (lines, damaged, [*lines, STRAY], [*lines[:-1], STRAY]):
            self.write_lines(stray)
            before = self.ledger_file.read_bytes()
            for write in (self.open, self.append_one):
                refusal = self.assert_refused(Reason.ENTRIES_AFTER_HEAD, write)
                self.assertEqual(ENTRIES, refusal.entry)
            self.assertEqual(before, self.ledger_file.read_bytes())
            self.assertEqual([], self.set_aside())

    def test_head_put_back_by_one_entry_leaves_a_notice(self):
        """Looks the same as a crash, so it is set aside, but never silently."""
        old_head = self.head_file.read_bytes()
        self.append_one()
        self.head_file.write_bytes(old_head)
        stray = self.lines()[ENTRIES]
        self.append_one()
        self.assert_recovered(stray)
        self.assertEqual(
            ((ENTRIES, Notice.ENTRIES_SET_ASIDE),),
            verify_ledger(self.place, self.public_key).notices,
        )

    def append_one(self) -> None:
        self.ledger.append(Kind.RUN_REFUSED, refused_run(9))

    def test_never_repairs_other_damage(self):
        lines = self.lines()
        lines[2] = lines[2].replace(b"run-2", b"run-8")
        self.write_lines(lines)
        self.add_stray()
        before = self.ledger_file.read_bytes()
        self.assert_refused(Reason.HASH_MISMATCH, self.open)
        self.assert_refused(
            Reason.HASH_MISMATCH, self.ledger.append, Kind.RUN_REFUSED, refused_run(9)
        )
        self.assertEqual(before, self.ledger_file.read_bytes())

    def test_notices_when_what_was_set_aside_is_changed_or_gone(self):
        self.add_stray()
        self.open()
        (path,) = self.place.glob(f"{SET_ASIDE_PREFIX}*")
        path.write_bytes(b"other")
        for _ in range(2):
            refusal = self.assert_refused(
                Reason.SET_ASIDE_DAMAGED, verify_ledger, self.place, self.public_key
            )
            self.assertEqual(ENTRIES, refusal.entry)
            self.assert_refused(Reason.SET_ASIDE_DAMAGED, self.open)
            path.unlink(missing_ok=True)

    def test_leaves_nothing_behind_when_the_key_cannot_sign(self):
        self.key.unlink()
        self.assert_refused(
            Reason.KEY_UNUSABLE, self.ledger.append, Kind.RUN_REFUSED, refused_run(9)
        )
        verify_ledger(self.place, self.public_key)


class CreateFailsTest(LedgerTest):
    """Whatever goes wrong, no half-made ledger stays behind."""

    def setUp(self) -> None:
        super().setUp()
        self.new = self.folder / "new" / "ledger"
        self.new.parent.mkdir()

    def test_key_that_cannot_sign(self):
        self.key.write_text("no key")
        self.assert_refused(Reason.KEY_UNUSABLE, self.create, self.new)
        self.assertEqual([], list(self.new.parent.iterdir()))

    def test_full_disk_at_each_step(self):
        for step in itertools.count(1):
            disk = FullDisk(step, Moment.BEFORE)
            try:
                self.create(self.new, disk=disk)
            except Refusal as refusal:
                self.assertEqual(Reason.WRITE_FAILED, refusal.reason)
            if self.new.exists():
                verify_ledger(self.new, self.public_key)
                self.assertGreater(step, 6)
                return
            self.assertEqual([], list(self.new.parent.iterdir()), step)


class FullDiskTest(LedgerTest):
    def test_full_at_each_step(self):
        for step in itertools.count(1):
            for moment in Moment:
                disk = FullDisk(step, moment)
                ledger = self.open(disk=disk)
                with self.subTest(step=step, moment=moment):
                    try:
                        ledger.append(Kind.RUN_REFUSED, refused_run(9))
                    except Exception as error:
                        self.assert_refused(Reason.WRITE_FAILED, self.again, error)
                    self.assertEqual(
                        len(self.lines()) - 1,
                        verify_ledger(self.place, self.public_key).head.seq,
                    )
                if disk.steps < step:
                    self.assertGreater(step, 6)  # an append has six steps
                    return

    def test_full_and_nothing_can_be_taken_back(self):
        ledger = self.open(disk=FullDiskThatKeepsTheRest(1, Moment.HALFWAY))
        self.assert_refused(
            Reason.WRITE_FAILED, ledger.append, Kind.RUN_REFUSED, refused_run(9)
        )
        self.assert_refused(
            Reason.ENTRIES_AFTER_HEAD, verify_ledger, self.place, self.public_key
        )
        self.open()
        verify_ledger(self.place, self.public_key)

    @staticmethod
    def again(error: Exception) -> None:
        raise error


class OtherProgramTest(LedgerTest):
    """Uses the ledger from programs of their own, some of which are killed."""

    def start(self, place: Path, action: str, name: str, count: int, *kill):
        return subprocess.Popen(
            [sys.executable, "-I", "-S", "-B", ledger_child.__file__]
            + [str(a) for a in (place, self.key, action, name, count, *kill)],
            stdout=subprocess.PIPE,
            text=True,
        )

    def kill_everywhere(self, action: str, prepare) -> int:
        """Kills a program at each step in turn. Returns how many steps there were."""
        for step in itertools.count(1):
            for moment in Moment:
                self.place = self.folder / f"{action}-{step}-{moment}"
                prepare()
                program = self.start(self.place, action, "safe", 2, step, moment)
                told_safe = program.communicate()[0].split()
                if program.returncode == 0:
                    return step - 1
                with self.subTest(action=action, step=step, moment=moment):
                    self.assertEqual(-signal.SIGKILL, program.returncode)
                    self.check_after_kill(told_safe)

    def check_after_kill(self, told_safe: list[str]) -> None:
        if not self.place.exists():
            self.assertEqual([], told_safe)
            self.create(self.place)
        self.open().append(Kind.RUN_REFUSED, refused_run(9))
        verify_ledger(self.place, self.public_key)
        found = [e[names.BODY].get(names.RUN_ID) for e in self.entries()]
        self.assertEqual(told_safe, [run for run in told_safe if run in found])

    def test_killed_while_appending(self):
        base = self.place
        steps = self.kill_everywhere(APPEND, lambda: shutil.copytree(base, self.place))
        self.assertEqual(2 * 6, steps)

    def test_killed_while_creating(self):
        steps = self.kill_everywhere(CREATE, lambda: None)
        self.assertGreater(steps, 2 * 6)

    def test_killed_while_recovering(self):
        base = self.place
        strays = []

        def prepare() -> None:
            shutil.copytree(base, self.place)
            with open(self.place / LEDGER_FILE, "ab") as file:
                file.write(STRAY)
            strays.append(self.place)

        steps = self.kill_everywhere(APPEND, prepare)
        self.assertGreater(steps, 2 * 6)
        for place in strays:
            kept = [p.read_bytes() for p in place.glob(f"{SET_ASIDE_PREFIX}*")]
            self.assertIn(STRAY, kept, place.name)

    def test_two_programs_at_once(self):
        each = 40
        programs = [self.start(self.place, APPEND, n, each) for n in ("one", "two")]
        told_safe = [run for p in programs for run in p.communicate()[0].split()]
        self.assertEqual([0, 0], [p.returncode for p in programs])
        report = verify_ledger(self.place, self.public_key)
        self.assertEqual(LAST + 2 * each, report.head.seq)
        found = [e[names.BODY].get(names.RUN_ID) for e in self.entries()][ENTRIES:]
        self.assertCountEqual(told_safe, found)
        self.assertEqual(2 * each, len(told_safe))
        self.assertNotEqual(found, sorted(found), "they never took turns")
