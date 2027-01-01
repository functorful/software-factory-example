import shutil
import stat
import subprocess
from datetime import timedelta
from unittest import mock

from control_plane.evidence import ledger, names
from control_plane.evidence.errors import Notice, Reason
from control_plane.evidence.ledger import (
    HEAD_FORMAT,
    LOCK_FILE,
    SET_ASIDE_PREFIX,
    KnownHead,
    Kind,
    Ledger,
    read_head,
    verify_ledger,
)
from control_plane.evidence.signing import Purpose, seal
from tests.evidence.ledger_support import (
    ENTRIES,
    MACHINE,
    LedgerTest,
    refused_run,
)
from tests.evidence.support import public

MIDDLE = 3
LAST = ENTRIES - 1
MANY = 1000


class AppendTest(LedgerTest):
    def test_accepts_its_own_ledger(self):
        report = verify_ledger(self.place, self.public_key)
        self.assertEqual(LAST, report.head.seq)
        self.assertEqual((), report.notices)
        self.assertEqual(report.head, read_head(self.place, self.public_key))
        self.assertEqual(list(range(ENTRIES)), [e[names.SEQ] for e in self.entries()])

    def test_append_returns_the_new_head(self):
        head = self.ledger.append(Kind.RUN_REFUSED, refused_run(9), {names.PRODUCT: "p"})
        self.assertEqual(head, read_head(self.place, self.public_key))
        self.assertEqual({names.PRODUCT: "p"}, self.entries()[-1][names.ATTRIBUTION])

    def test_accepts_a_copy_without_the_lock_file(self):
        (self.place / LOCK_FILE).unlink()
        self.assertEqual(LAST, verify_ledger(self.place, self.public_key).head.seq)

    def test_goes_on_after_opening_again(self):
        head = self.open().append(Kind.RUN_REFUSED, refused_run(9))
        self.assertEqual(LAST + 1, head.seq)
        verify_ledger(self.place, self.public_key)

    def test_only_the_owner_can_read_it(self):
        self.assertEqual(0o700, stat.S_IMODE(self.place.stat().st_mode))
        for path in self.place.iterdir():
            self.assertEqual(0o600, stat.S_IMODE(path.stat().st_mode), path.name)

    def test_refuses_a_ledger_others_can_read(self):
        for path, mode in ((self.ledger_file, 0o644), (self.place, 0o750)):
            before = stat.S_IMODE(path.stat().st_mode)
            path.chmod(mode)
            self.assert_refused(Reason.OPEN_TO_OTHERS, self.open)
            path.chmod(before)

    def test_refuses_a_place_inside_a_git_repository(self):
        repository = self.folder / "repository"
        subprocess.run(["git", "init", "-q", repository], check=True)
        self.assert_refused(
            Reason.INSIDE_REPOSITORY, self.create, repository / "ledger"
        )
        shutil.move(self.place, repository / "ledger")
        self.place = repository / "ledger"
        self.assert_refused(Reason.INSIDE_REPOSITORY, self.open)

    def test_refuses_keys_that_are_no_pair(self):
        """Otherwise it signs a head that its own public key refuses."""
        new = self.folder / "new"
        other = public(self.other_key)
        self.assert_refused(
            Reason.SIGNATURE_INVALID, Ledger.create, new, self.key, other, MACHINE
        )
        self.assertEqual([], list(self.folder.glob("*new*")))
        ledger = Ledger.open(self.place, self.other_key, self.public_key)
        before = self.lines()
        self.assert_refused(
            Reason.SIGNATURE_INVALID, ledger.append, Kind.RUN_REFUSED, refused_run(9)
        )
        self.assertEqual(before, self.lines())
        verify_ledger(self.place, self.public_key)

    def test_never_replaces_a_ledger(self):
        before = self.lines()
        self.assert_refused(Reason.LEDGER_EXISTS, self.create, self.place)
        self.assertEqual(before, self.lines())

    def test_refuses_wrong_entries_and_writes_nothing(self):
        good = refused_run(9)
        cases = [
            (Reason.KIND_UNKNOWN, "run.unknown", good, {}),
            (Reason.KIND_RESERVED, Kind.LEDGER_OPENED, {names.MACHINE: MACHINE}, {}),
            (Reason.KIND_RESERVED, Kind.LEDGER_RECOVERED, {}, {}),
            (Reason.FIELD_MISSING, Kind.RUN_REFUSED, {names.RUN_ID: "run-9"}, {}),
            (Reason.FIELD_UNKNOWN, Kind.RUN_REFUSED, {**good, "more": 1}, {}),
            (Reason.FIELD_INVALID, Kind.RUN_REFUSED, {**good, names.RUN_ID: 1}, {}),
            (Reason.FIELD_UNKNOWN, Kind.RUN_REFUSED, good, {"colour": "red"}),
            (Reason.FIELD_INVALID, Kind.RUN_REFUSED, good, {names.PRODUCT: ""}),
        ]
        before = self.lines()
        for reason, kind, body, attribution in cases:
            with self.subTest(reason=reason, kind=kind):
                self.assert_refused(
                    reason, self.ledger.append, kind, body, attribution
                )
        self.assertEqual(before, self.lines())

    def test_refuses_a_machine_name_that_is_no_label(self):
        self.assert_refused(
            Reason.FIELD_INVALID,
            Ledger.create,
            self.folder / "new", self.key, self.public_key, "somebodys-laptop.local",
        )
        self.assertFalse((self.folder / "new").exists())

    def test_clock_jumps_back(self):
        self.clock.now -= timedelta(days=1)
        self.ledger.append(Kind.RUN_REFUSED, refused_run(9))
        report = verify_ledger(self.place, self.public_key)
        self.assertEqual(LAST + 1, report.head.seq)
        self.assertEqual(((LAST + 1, Notice.CLOCK_WENT_BACK),), report.notices)

    def test_many_entries(self):
        self.fill(self.ledger, MANY - ENTRIES)
        self.assertEqual(MANY - 1, verify_ledger(self.place, self.public_key).head.seq)


class WhileOpenTest(LedgerTest):
    """The files change between two entries of a program that has the ledger open."""

    def assert_append_refused(self, reason: Reason, entry: int) -> None:
        before = self.lines(), self.head_file.read_bytes()
        refusal = self.assert_refused(
            reason, self.ledger.append, Kind.RUN_REFUSED, refused_run(9)
        )
        self.assertEqual(entry, refusal.entry)
        self.assertEqual(before, (self.lines(), self.head_file.read_bytes()))

    def test_earlier_entry_changed(self):
        lines = self.lines()
        lines[MIDDLE] = lines[MIDDLE].replace(b"run-3", b"run-8")
        self.write_lines(lines)
        self.assert_append_refused(Reason.HASH_MISMATCH, MIDDLE)

    def test_entries_are_read_only_from_a_good_ledger(self):
        self.assertEqual(self.entries(), self.ledger.entries())
        self.assertEqual(self.entries()[MIDDLE:], self.ledger.entries(MIDDLE))
        lines = self.lines()
        lines[MIDDLE] = lines[MIDDLE].replace(b"run-3", b"run-8")
        self.write_lines(lines)
        self.assert_refused(Reason.HASH_MISMATCH, self.ledger.entries, LAST)

    def test_old_copy_put_back(self):
        old = self.ledger_file.read_bytes(), self.head_file.read_bytes()
        self.ledger.append(Kind.RUN_REFUSED, refused_run(7))
        self.ledger_file.write_bytes(old[0])
        self.head_file.write_bytes(old[1])
        self.assert_append_refused(Reason.OLDER_THAN_KNOWN_HEAD, LAST + 1)

    def test_only_the_head_put_back(self):
        old = self.head_file.read_bytes()
        self.ledger.append(Kind.RUN_REFUSED, refused_run(7))
        self.head_file.write_bytes(old)
        self.assert_append_refused(Reason.OLDER_THAN_KNOWN_HEAD, LAST + 1)

    def test_what_was_set_aside_changed(self):
        with open(self.ledger_file, "ab") as file:
            file.write(b"stray\n")
        self.ledger = self.open()
        self.ledger.append(Kind.RUN_REFUSED, refused_run(7))
        (path,) = self.place.glob(f"{SET_ASIDE_PREFIX}*")
        path.write_bytes(b"changed")
        self.assert_append_refused(Reason.SET_ASIDE_DAMAGED, ENTRIES)

    def test_reads_the_entries_again_only_after_a_change(self):
        with mock.patch.object(ledger, "_check_chain") as check:
            self.fill(self.ledger)
        check.assert_not_called()
        verify_ledger(self.place, self.public_key)

    def test_goes_on_after_another_writer(self):
        self.open().append(Kind.RUN_REFUSED, refused_run(7))
        head = self.ledger.append(Kind.RUN_REFUSED, refused_run(8))
        self.assertEqual(LAST + 2, head.seq)
        verify_ledger(self.place, self.public_key)


class AttackTest(LedgerTest):
    def assert_noticed(self, reason: Reason, entry: int, *known: KnownHead) -> None:
        refusal = self.assert_refused(
            reason, verify_ledger, self.place, self.public_key, known
        )
        self.assertEqual(entry, refusal.entry)

    def test_changed_character(self):
        lines = self.lines()
        lines[MIDDLE] = lines[MIDDLE].replace(b"run-3", b"run-8")
        self.write_lines(lines)
        self.assert_noticed(Reason.HASH_MISMATCH, MIDDLE)

    def test_changed_entry_with_new_hash(self):
        entries = self.entries()
        entries[MIDDLE][names.BODY][names.RUN_ID] = "run-8"
        entries[MIDDLE] = self.with_new_hash(entries[MIDDLE])
        self.write_entries(entries)
        self.assert_noticed(Reason.LINK_BROKEN, MIDDLE + 1)

    def test_removed_entry(self):
        lines = self.lines()
        self.write_lines(lines[:MIDDLE] + lines[MIDDLE + 1 :])
        self.assert_noticed(Reason.WRONG_NUMBER, MIDDLE)

    def test_inserted_entry(self):
        entries = self.entries()
        extra = self.with_new_hash(
            {
                **entries[MIDDLE],
                names.PREV: entries[MIDDLE - 1][names.HASH],
                names.BODY: refused_run(8),
            }
        )
        self.write_entries(entries[:MIDDLE] + [extra] + entries[MIDDLE:])
        self.assert_noticed(Reason.WRONG_NUMBER, MIDDLE + 1)

    def test_swapped_entries(self):
        lines = self.lines()
        lines[MIDDLE], lines[MIDDLE + 1] = lines[MIDDLE + 1], lines[MIDDLE]
        self.write_lines(lines)
        self.assert_noticed(Reason.WRONG_NUMBER, MIDDLE)

    def test_repeated_entry(self):
        lines = self.lines()
        self.write_lines(lines[: MIDDLE + 1] + lines[MIDDLE:])
        self.assert_noticed(Reason.WRONG_NUMBER, MIDDLE + 1)

    def test_changed_last_entry_with_new_hash(self):
        entries = self.entries()
        entries[LAST][names.BODY][names.RUN_ID] = "run-8"
        entries[LAST] = self.with_new_hash(entries[LAST])
        self.write_entries(entries)
        self.assert_noticed(Reason.HEAD_MISMATCH, LAST)

    def test_cut_at_the_end(self):
        self.write_lines(self.lines()[:-2])
        self.assert_noticed(Reason.CHAIN_CUT, LAST - 1)

    def test_cut_inside_the_last_entry(self):
        lines = self.lines()
        self.write_lines([*lines[:-1], lines[-1][:-5]])
        self.assert_noticed(Reason.CHAIN_CUT, LAST)

    def test_entry_added_after_the_head(self):
        self.write_lines(self.lines() + [b"anything\n"])
        self.assert_noticed(Reason.ENTRIES_AFTER_HEAD, LAST + 1)

    def test_rewritten_without_the_key(self):
        entries = self.entries()
        entries[1][names.BODY][names.RUN_ID] = "run-8"
        self.write_entries(self.rewritten(entries))
        self.assert_noticed(Reason.HEAD_MISMATCH, LAST)

    def test_entries_of_another_ledger(self):
        entries = [{**entry, names.LEDGER: "0" * 32} for entry in self.entries()]
        self.write_entries(self.rewritten(entries))
        self.assert_noticed(Reason.OTHER_LEDGER, 0)

    def test_head_signed_with_another_key(self):
        self.sign_head(LAST, self.entries()[LAST][names.HASH], key=self.other_key)
        self.assert_refused(
            Reason.SIGNATURE_INVALID, verify_ledger, self.place, self.public_key
        )

    def test_head_signed_for_another_purpose(self):
        self.sign_head(
            LAST, self.entries()[LAST][names.HASH], purpose=Purpose.RUN_MANIFEST
        )
        self.assert_refused(
            Reason.SIGNATURE_INVALID, verify_ledger, self.place, self.public_key
        )

    def test_head_removed(self):
        self.head_file.unlink()
        self.assert_missing(Reason.HEAD_MISSING)

    def test_entries_removed(self):
        self.ledger_file.unlink()
        self.assert_missing(Reason.LEDGER_MISSING)

    def test_ledger_removed(self):
        shutil.rmtree(self.place)
        self.assert_missing(Reason.LEDGER_MISSING)
        self.assertFalse(self.place.exists())

    def assert_missing(self, reason: Reason) -> None:
        self.assert_refused(reason, verify_ledger, self.place, self.public_key)
        self.assert_refused(reason, self.open)
        self.assert_refused(
            reason, self.ledger.append, Kind.RUN_REFUSED, refused_run(9)
        )

    def test_other_spacing(self):
        lines = self.lines()
        lines[MIDDLE] = lines[MIDDLE].replace(b'"seq":3', b'"seq": 3')
        self.write_lines(lines)
        self.assert_noticed(Reason.NOT_CANONICAL, MIDDLE)

    def test_repeated_key(self):
        lines = self.lines()
        lines[MIDDLE] = lines[MIDDLE].replace(b'"seq":3', b'"seq":3,"seq":3')
        self.write_lines(lines)
        self.assert_noticed(Reason.DUPLICATE_KEY, MIDDLE)

    def test_float(self):
        lines = self.lines()
        lines[MIDDLE] = lines[MIDDLE].replace(b'"seq":3', b'"seq":3.0')
        self.write_lines(lines)
        self.assert_noticed(Reason.FLOAT, MIDDLE)

    def test_old_copy_put_back(self):
        old = self.folder / "old"
        shutil.copytree(self.place, old)
        later = self.ledger.append(Kind.RUN_REFUSED, refused_run(9))
        shutil.rmtree(self.place)
        shutil.move(old, self.place)
        self.assertEqual(LAST, verify_ledger(self.place, self.public_key).head.seq)
        self.assert_noticed(
            Reason.OLDER_THAN_KNOWN_HEAD, later.seq, KnownHead(later.seq, later.hash)
        )

    def test_rewritten_with_the_key(self):
        known = read_head(self.place, self.public_key)
        entries = self.entries()
        entries[1][names.BODY][names.RUN_ID] = "run-8"
        entries = self.rewritten(entries)
        self.write_entries(entries)
        self.sign_head(LAST, entries[LAST][names.HASH])
        self.assertEqual(LAST, verify_ledger(self.place, self.public_key).head.seq)
        self.assert_noticed(
            Reason.KNOWN_HEAD_MISMATCH, LAST, KnownHead(known.seq, known.hash)
        )

    def test_known_heads_of_an_honest_ledger(self):
        known = [KnownHead(e[names.SEQ], e[names.HASH]) for e in self.entries()]
        verify_ledger(self.place, self.public_key, known)

    def test_first_entry_must_open_the_ledger(self):
        entries = self.rewritten(self.entries()[1:])
        self.write_entries(entries)
        self.sign_head(LAST - 1, entries[-1][names.HASH])
        self.assert_noticed(Reason.KIND_RESERVED, 0)

    def test_unknown_format(self):
        entries = self.entries()
        entries[MIDDLE][names.FORMAT] = "factory-ledger/2"
        self.write_entries(entries)
        self.assert_noticed(Reason.FIELD_INVALID, MIDDLE)

    def sign_head(self, seq: int, hash_: str, key=None, purpose=Purpose.LEDGER_HEAD):
        content = {
            names.FORMAT: HEAD_FORMAT,
            names.LEDGER: self.entries()[0][names.LEDGER],
            names.SEQ: seq,
            names.HASH: hash_,
        }
        self.head_file.write_bytes(seal(content, key or self.key, purpose))
