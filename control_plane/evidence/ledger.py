"""The evidence ledger: an append-only chain of entries with a signed head.

Each entry holds the hash of the one before. The head names the last entry and is signed
with the evidence key, so a chain that was cut or rewritten without the key is noticed.
Going back to an old copy, or rewriting with the key, is noticed only against a head that
was recorded elsewhere.
"""

import fcntl
import hashlib
import os
import secrets
import stat
from collections.abc import Callable, Iterable, Iterator, Mapping
from contextlib import contextmanager
from datetime import UTC, datetime
from enum import StrEnum
from pathlib import Path
from typing import Any, BinaryIO, NamedTuple

from control_plane.evidence import fields
from control_plane.evidence.canonical import canonical, digest, parse_canonical
from control_plane.evidence.errors import Notice, Reason, Refusal
from control_plane.evidence.signing import Purpose, seal, unseal

FORMAT = "factory-ledger/1"
HEAD_FORMAT = "factory-ledger-head/1"
LEDGER_FILE = "ledger.jsonl"
HEAD_FILE = "head.json"
LOCK_FILE = "lock"
ZERO_HASH = "0" * 64

_FOLDER_MODE = 0o700
_FILE_MODE = 0o600
_OTHERS = 0o077


class Kind(StrEnum):
    LEDGER_OPENED = "ledger.opened"
    LEDGER_RECOVERED = "ledger.recovered"
    RUN_MANIFEST = "run.manifest"
    RUN_REFUSED = "run.refused"


# Only the ledger itself writes these.
_RESERVED = frozenset({Kind.LEDGER_OPENED, Kind.LEDGER_RECOVERED})

# What each kind must hold. A later component adds its kinds here.
BODIES: dict[str, fields.Check] = {
    Kind.LEDGER_OPENED: fields.record({"machine": fields.machine_label}),
    Kind.LEDGER_RECOVERED: fields.record(
        {"set_aside_sha256": fields.sha256, "set_aside_bytes": fields.count}
    ),
    Kind.RUN_MANIFEST: fields.record({"manifest": fields.any_object}),
    Kind.RUN_REFUSED: fields.record(
        {
            "run_id": fields.run_label,
            "reasons": fields.list_of(
                fields.record({"reason": fields.text}, {"path": fields.text})
            ),
        }
    ),
}

# The attribution key of the blueprint's chapter 8.
ATTRIBUTION: dict[str, fields.Check] = {
    "product": fields.text,
    "intent": fields.text,
    "plan": fields.text,
    "task": fields.text,
    "attempt": fields.count,
    "cell": fields.text,
    "call": fields.text,
    "role_class": fields.text,
    "catalog_role": fields.text,
    "model": fields.text,
    "tier": fields.text,
    "harness_version": fields.text,
    "agent_adapter": fields.text,
    "operator": fields.operator_label,
    "routine": fields.text,
}

_ledger_id = fields.matching(r"[0-9a-f]{32}")
_check_entry = fields.record(
    {
        "format": fields.one_of([FORMAT]),
        "ledger": _ledger_id,
        "seq": fields.count,
        "prev": fields.sha256,
        "time": fields.utc_time,
        "kind": fields.text,
        "attribution": fields.record({}, ATTRIBUTION),
        "body": fields.any_object,
        "hash": fields.sha256,
    }
)
_check_head = fields.record(
    {
        "format": fields.one_of([HEAD_FORMAT]),
        "ledger": _ledger_id,
        "seq": fields.count,
        "hash": fields.sha256,
    }
)


class Head(NamedTuple):
    """The last entry of a ledger."""

    ledger: str
    seq: int
    hash: str


class KnownHead(NamedTuple):
    """A head that was recorded somewhere else, for example in a merge commit."""

    seq: int
    hash: str


class Report(NamedTuple):
    """What a good ledger holds. A notice is the number of an entry and what is odd."""

    head: Head
    notices: tuple[tuple[int, Notice], ...]


class Disk:
    """Every change to the disk goes through here, so that tests can make it fail."""

    def write(self, file: int, data: bytes) -> None:
        while data:
            data = data[os.write(file, data) :]

    def flush(self, file: int) -> None:
        # On macOS fsync leaves the data in the memory of the drive.
        if hasattr(fcntl, "F_FULLFSYNC"):
            fcntl.fcntl(file, fcntl.F_FULLFSYNC)
        else:
            os.fsync(file)

    def rename(self, source: Path, target: Path) -> None:
        os.rename(source, target)

    def truncate(self, file: int, size: int) -> None:
        os.ftruncate(file, size)


def utc_now() -> datetime:
    return datetime.now(UTC)


def utc_text(time: datetime) -> str:
    return time.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def entry_hash(entry: Mapping[str, Any]) -> str:
    """The hash of an entry, computed without its field `hash`."""
    return digest({name: value for name, value in entry.items() if name != "hash"})


def read_head(folder: Path, public_key: Path) -> Head:
    """The signed head. It says nothing about the entries before it."""
    if not (folder / LEDGER_FILE).is_file():
        raise Refusal(Reason.LEDGER_MISSING, "no ledger at the given path")
    try:
        data = (folder / HEAD_FILE).read_bytes()
    except FileNotFoundError:
        raise Refusal(Reason.HEAD_MISSING, "the ledger has no head") from None
    content = unseal(data, public_key, Purpose.LEDGER_HEAD)
    _check_head(content, "head")
    return Head(content["ledger"], content["seq"], content["hash"])


def verify_ledger(
    folder: Path, public_key: Path, known_heads: Iterable[KnownHead] = ()
) -> Report:
    """Checks the whole chain. Raises a Refusal at the first wrong entry."""
    with _shared_lock(folder):
        head = read_head(folder, public_key)
        with open(folder / LEDGER_FILE, "rb") as file:
            notices = _check_chain(file, head, known_heads)
            if file.read(1):
                raise Refusal(
                    Reason.ENTRIES_AFTER_HEAD,
                    "from a crash, or from someone without the key",
                    head.seq + 1,
                )
    return Report(head, notices)


class Ledger:
    """A ledger that can be written to. One folder per machine."""

    def __init__(
        self,
        folder: Path,
        private_key: Path,
        public_key: Path,
        clock: Callable[[], datetime],
        disk: Disk,
    ) -> None:
        """For create and open only."""
        self._folder = folder
        self._private_key = private_key
        self._public_key = public_key
        self._clock = clock
        self._disk = disk

    @classmethod
    def create(
        cls,
        folder: Path,
        private_key: Path,
        public_key: Path,
        machine: str,
        clock: Callable[[], datetime] = utc_now,
        disk: Disk = Disk(),
    ) -> "Ledger":
        """Makes a new ledger. The folder appears complete or not at all."""
        folder = folder.resolve()
        _refuse_repository(folder)
        if folder.exists():
            raise Refusal(Reason.LEDGER_EXISTS, "something is at the given path")
        ledger = cls(folder, private_key, public_key, clock, disk)
        entry = ledger._entry(
            Head(secrets.token_hex(16), -1, ZERO_HASH),
            Kind.LEDGER_OPENED,
            {"machine": machine},
            {},
        )
        draft = folder.with_name(f".{folder.name}-{secrets.token_hex(4)}")
        with _clear_disk_errors():
            draft.mkdir(mode=_FOLDER_MODE)
            ledger._write_file(draft / LOCK_FILE, b"")
            ledger._write_file(draft / LEDGER_FILE, _line(entry))
            ledger._write_file(draft / HEAD_FILE, ledger._sealed_head(entry))
            ledger._flush_folder(draft)
            disk.rename(draft, folder)
            ledger._flush_folder(folder.parent)
        return ledger

    @classmethod
    def open(
        cls,
        folder: Path,
        private_key: Path,
        public_key: Path,
        clock: Callable[[], datetime] = utc_now,
        disk: Disk = Disk(),
    ) -> "Ledger":
        """Opens a ledger after checking all of it. Never makes a missing one."""
        folder = folder.resolve()
        _refuse_repository(folder)
        ledger = cls(folder, private_key, public_key, clock, disk)
        read_head(folder, public_key)
        for path in (folder, folder / LEDGER_FILE, folder / HEAD_FILE):
            if stat.S_IMODE(path.stat().st_mode) & _OTHERS:
                raise Refusal(Reason.OPEN_TO_OTHERS, path.name)
        verify_ledger(folder, public_key)
        return ledger

    def head(self) -> Head:
        return read_head(self._folder, self._public_key)

    def append(
        self, kind: str, body: Mapping[str, Any], attribution: Mapping[str, Any] = {}
    ) -> Head:
        """Adds an entry. It exists for good once this has returned.

        After an error it normally does not exist. If only the very last flush failed,
        it does, and the ledger is good either way.
        """
        if kind in _RESERVED:
            raise Refusal(Reason.KIND_RESERVED, kind)
        with self._lock():
            head = self.head()
            entry = self._entry(head, kind, dict(body), dict(attribution))
            with open(self._folder / LEDGER_FILE, "r+b", buffering=0) as file:
                size = self._end_of_chain(file, head)
                self._write_entry(file.fileno(), size, entry)
        return _head_of(entry)

    def _entry(
        self, head: Head, kind: str, body: dict[str, Any], attribution: dict[str, Any]
    ) -> dict[str, Any]:
        entry = {
            "format": FORMAT,
            "ledger": head.ledger,
            "seq": head.seq + 1,
            "prev": head.hash,
            "time": utc_text(self._clock()),
            "kind": str(kind),
            "attribution": attribution,
            "body": body,
        }
        entry["hash"] = entry_hash(entry)
        _check_content(entry)
        return entry

    def _end_of_chain(self, file: BinaryIO, head: Head) -> int:
        """Where the next entry goes. Looks at the last entry only, to stay fast."""
        size = file.seek(0, os.SEEK_END)
        last = _last_line(file, size)
        try:
            entry = parse_canonical(last)
            _check_content(entry)
            if _head_of(entry) == head and entry_hash(entry) == head.hash:
                return size
        except Refusal:
            pass  # the full check below names the reason
        file.seek(0)
        _check_chain(file, head)
        raise Refusal(Reason.ENTRIES_AFTER_HEAD, entry=head.seq + 1)

    def _write_entry(self, file: int, size: int, entry: dict[str, Any]) -> None:
        with _clear_disk_errors():
            try:
                os.lseek(file, size, os.SEEK_SET)
                self._disk.write(file, _line(entry))
                self._disk.flush(file)
                self._replace(HEAD_FILE, self._sealed_head(entry))
            except OSError:
                # Take the entry back, unless the head already names it.
                if self.head().hash != entry["hash"]:
                    self._disk.truncate(file, size)
                raise

    def _sealed_head(self, entry: Mapping[str, Any]) -> bytes:
        content = {"format": HEAD_FORMAT, **_head_of(entry)._asdict()}
        return seal(content, self._private_key, Purpose.LEDGER_HEAD)

    def _replace(self, name: str, data: bytes) -> None:
        """Puts a new file in the place of the old one, all of it or nothing."""
        draft = self._folder / f"{name}.new"
        self._write_file(draft, data)
        self._disk.rename(draft, self._folder / name)
        self._flush_folder(self._folder)

    def _write_file(self, path: Path, data: bytes) -> None:
        file = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, _FILE_MODE)
        try:
            self._disk.write(file, data)
            self._disk.flush(file)
        finally:
            os.close(file)

    def _flush_folder(self, folder: Path) -> None:
        file = os.open(folder, os.O_RDONLY)
        try:
            self._disk.flush(file)
        finally:
            os.close(file)

    @contextmanager
    def _lock(self) -> Iterator[None]:
        if not self._folder.is_dir():
            raise Refusal(Reason.LEDGER_MISSING, "no ledger at the given path")
        file = os.open(self._folder / LOCK_FILE, os.O_RDWR | os.O_CREAT, _FILE_MODE)
        try:
            fcntl.flock(file, fcntl.LOCK_EX)
            yield
        finally:
            os.close(file)


def _line(entry: Mapping[str, Any]) -> bytes:
    return canonical(dict(entry)) + b"\n"


def _head_of(entry: Mapping[str, Any]) -> Head:
    return Head(entry["ledger"], entry["seq"], entry["hash"])


def _check_content(entry: Any) -> None:
    """The entry alone: its fields, its kind and what that kind must hold."""
    _check_entry(entry, "entry")
    kind = entry["kind"]
    if kind not in BODIES:
        raise Refusal(Reason.KIND_UNKNOWN, ascii(kind))
    if (kind == Kind.LEDGER_OPENED) != (entry["seq"] == 0):
        raise Refusal(Reason.KIND_RESERVED, "the first entry opens the ledger, no other")
    BODIES[kind](entry["body"], "body")


def _check_chain(
    file: BinaryIO, head: Head, known_heads: Iterable[KnownHead] = ()
) -> tuple[tuple[int, Notice], ...]:
    """Reads the entries up to the head, and leaves the file right after them."""
    known = set(known_heads)
    notices = []
    previous_hash, previous_time = ZERO_HASH, ""
    for number in range(head.seq + 1):
        line = file.readline()
        if not line.endswith(b"\n"):
            raise Refusal(Reason.CHAIN_CUT, f"the head is entry {head.seq}", number)
        try:
            entry = parse_canonical(line[:-1])
            _check_link(entry, head.ledger, number, previous_hash)
        except Refusal as refusal:
            raise Refusal(refusal.reason, refusal.detail, number) from None
        if any(k.seq == number and k.hash != entry["hash"] for k in known):
            raise Refusal(Reason.KNOWN_HEAD_MISMATCH, entry=number)
        if entry["time"] < previous_time:
            notices.append((number, Notice.CLOCK_WENT_BACK))
        previous_hash, previous_time = entry["hash"], entry["time"]
    if previous_hash != head.hash:
        raise Refusal(Reason.HEAD_MISMATCH, "not the entry that was signed", head.seq)
    for k in sorted(known):
        if k.seq > head.seq:
            raise Refusal(Reason.OLDER_THAN_KNOWN_HEAD, entry=k.seq)
    return tuple(notices)


def _check_link(entry: Any, ledger: str, number: int, previous_hash: str) -> None:
    _check_entry(entry, "entry")
    if entry["ledger"] != ledger:
        raise Refusal(Reason.OTHER_LEDGER)
    if entry["seq"] != number:
        raise Refusal(Reason.WRONG_NUMBER, f"it says {entry['seq']}")
    if entry["prev"] != previous_hash:
        raise Refusal(Reason.LINK_BROKEN, "the entry before it was changed")
    if entry_hash(entry) != entry["hash"]:
        raise Refusal(Reason.HASH_MISMATCH, "the entry was changed")
    _check_content(entry)


def _last_line(file: BinaryIO, size: int) -> bytes:
    """The last complete line, without its end. Empty if the file does not end in one."""
    step = 65536
    start = size
    data = b""
    while start > 0 and data.count(b"\n") < 2:
        start = max(0, start - step)
        file.seek(start)
        data = file.read(size - start)
    if not data.endswith(b"\n"):
        return b""
    return data[:-1].rsplit(b"\n", 1)[-1]


def _refuse_repository(folder: Path) -> None:
    for place in (folder, *folder.parents):
        if (place / ".git").exists():
            raise Refusal(
                Reason.INSIDE_REPOSITORY, "a ledger never lies in a git repository"
            )


@contextmanager
def _shared_lock(folder: Path) -> Iterator[None]:
    """Waits for a program that is writing. A copy without a lock file is just read."""
    try:
        file = os.open(folder / LOCK_FILE, os.O_RDONLY)
    except FileNotFoundError:
        yield
        return
    try:
        fcntl.flock(file, fcntl.LOCK_SH)
        yield
    finally:
        os.close(file)


@contextmanager
def _clear_disk_errors() -> Iterator[None]:
    try:
        yield
    except OSError as error:
        raise Refusal(Reason.WRITE_FAILED, error.strerror or "unknown") from error
