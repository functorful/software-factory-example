"""A throwaway ledger, and what an attacker without the key can do to its files."""

from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from control_plane.evidence import names
from control_plane.evidence.canonical import canonical, parse
from control_plane.evidence.ledger import (
    HEAD_FILE,
    LEDGER_FILE,
    ZERO_HASH,
    Kind,
    Ledger,
    entry_hash,
)
from tests.evidence.support import EvidenceTest, make_key, public

MACHINE = "machine-1"
OTHER_MACHINE = "machine-2"
START = datetime(2026, 1, 1, tzinfo=UTC)
ENTRIES = 6  # with the first entry, which the ledger writes itself


def refused_run(number: int) -> dict[str, Any]:
    """A small body of a kind that needs no manifest."""
    return {
        names.RUN_ID: f"run-{number}",
        names.REASONS: [{names.REASON: "untracked-file", names.PATH: "a"}],
    }


class SteadyClock:
    """One second later at each call, or whatever the test sets."""

    def __init__(self) -> None:
        self.now = START

    def __call__(self) -> datetime:
        self.now += timedelta(seconds=1)
        return self.now


class LedgerTest(EvidenceTest):
    def setUp(self) -> None:
        super().setUp()
        self.key = make_key(self.folder)
        self.public_key = public(self.key)
        self.other_key = make_key(self.folder, "other")
        self.clock = SteadyClock()
        self.place = self.folder / "ledger"
        self.ledger = self.create(self.place)
        self.fill(self.ledger)

    def create(self, place: Path, **options) -> Ledger:
        options.setdefault("clock", self.clock)
        return Ledger.create(place, self.key, self.public_key, MACHINE, **options)

    def open(self, **options) -> Ledger:
        options.setdefault("clock", self.clock)
        return Ledger.open(self.place, self.key, self.public_key, **options)

    def fill(self, ledger: Ledger, entries: int = ENTRIES - 1) -> None:
        for number in range(1, entries + 1):
            ledger.append(Kind.RUN_REFUSED, refused_run(number))

    # What someone who can write the files, but has no key, can do

    @property
    def ledger_file(self) -> Path:
        return self.place / LEDGER_FILE

    @property
    def head_file(self) -> Path:
        return self.place / HEAD_FILE

    def lines(self) -> list[bytes]:
        return self.ledger_file.read_bytes().splitlines(keepends=True)

    def entries(self) -> list[dict[str, Any]]:
        return [parse(line) for line in self.lines()]

    def write_lines(self, lines: list[bytes]) -> None:
        self.ledger_file.write_bytes(b"".join(lines))

    def write_entries(self, entries: list[dict[str, Any]]) -> None:
        self.write_lines([canonical(entry) + b"\n" for entry in entries])

    @staticmethod
    def with_new_hash(entry: dict[str, Any]) -> dict[str, Any]:
        return {**entry, names.HASH: entry_hash(entry)}

    def rewritten(self, entries: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """The same entries, numbered and linked again from the start."""
        result, previous = [], ZERO_HASH
        for number, entry in enumerate(entries):
            entry = self.with_new_hash({**entry, names.SEQ: number, names.PREV: previous})
            previous = entry[names.HASH]
            result.append(entry)
        return result
