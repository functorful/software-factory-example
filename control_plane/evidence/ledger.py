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
import shutil
import stat
from collections.abc import Callable, Iterable, Iterator, Mapping
from contextlib import contextmanager
from datetime import UTC, datetime
from enum import StrEnum
from pathlib import Path
from typing import Any, BinaryIO, NamedTuple

from control_plane.evidence import fields, names
from control_plane.evidence.canonical import canonical, digest, parse_canonical
from control_plane.evidence.errors import Notice, Reason, Refusal
from control_plane.evidence.signing import Purpose, seal, unseal

FORMAT = "factory-ledger/1"
HEAD_FORMAT = "factory-ledger-head/1"
LEDGER_FILE = "ledger.jsonl"
HEAD_FILE = "head.json"
LOCK_FILE = "lock"
SET_ASIDE_PREFIX = "set-aside-"
ZERO_HASH = "0" * 64

_FOLDER_MODE = 0o700
_FILE_MODE = 0o600
_OTHERS = 0o077


class Kind(StrEnum):
    LEDGER_OPENED = "ledger.opened"
    LEDGER_RECOVERED = "ledger.recovered"
    RUN_MANIFEST = "run.manifest"
    RUN_REFUSED = "run.refused"
    CELL_STARTED = "cell.started"
    CELL_REFUSED = "cell.refused"
    CELL_STOPPED = "cell.stopped"
    CELL_ATTEMPT = "cell.attempt"
    MODEL_CALL = "model.call"
    RESOURCE_REQUEST = "resource.request"


class FirewallRule(StrEnum):
    """What a try from inside the cell showed before its gate opened."""

    VERIFIED = "verified"
    MISSING = "missing"  # only a test can open the gate then


class IsolationLevel(StrEnum):
    """What keeps a cell apart from the host and from other cells."""

    KERNEL_PER_CELL = "kernel-per-cell"


class StopReason(StrEnum):
    AGENT_ENDED = "agent-ended"
    KILLED = "killed"
    ATTEMPTS = "attempts"
    TIME_LIMIT = "time-limit"
    GUARD_LOST = "guard-lost"


class CountsAs(StrEnum):
    """A workspace is output only if the agent ended by itself."""

    OUTPUT = "output"
    EVIDENCE = "evidence"


class Source(StrEnum):
    """Who saw a blocked try."""

    GUARD = "guard"
    NAMES = "names"
    GATEWAY = "gateway"
    BROKER = "broker"


class CallStatus(StrEnum):
    COMPLETE = "complete"
    REFUSED = "refused"  # never sent
    ENDED = "ended"  # the answer held something forbidden
    FAILED = "failed"


class RequestStatus(StrEnum):
    SERVED = "served"
    REFUSED = "refused"


# Only the ledger itself writes these.
_RESERVED = frozenset({Kind.LEDGER_OPENED, Kind.LEDGER_RECOVERED})

# What each kind must hold. A later component adds its kinds here.
BODIES: dict[str, fields.Check] = {
    Kind.LEDGER_OPENED: fields.record({names.MACHINE: fields.machine_label}),
    Kind.LEDGER_RECOVERED: fields.record(
        {names.SET_ASIDE_SHA256: fields.sha256, names.SET_ASIDE_BYTES: fields.count}
    ),
    Kind.RUN_MANIFEST: fields.record({names.MANIFEST: fields.any_object}),
    Kind.RUN_REFUSED: fields.record(
        {
            names.RUN_ID: fields.run_label,
            names.REASONS: fields.list_of(
                fields.record({names.REASON: fields.text}, {names.PATH: fields.file_name})
            ),
        }
    ),
    Kind.CELL_STARTED: fields.record(
        {
            names.RUNTIME: fields.record(
                {names.NAME: fields.text, names.VERSION: fields.text}
            ),
            names.ISOLATION_LEVEL: fields.one_of(IsolationLevel),
            names.KERNEL_SHA256: fields.sha256,
            names.IMAGE_DIGEST: fields.matching(r"sha256:[0-9a-f]{64}"),
            names.NETWORK_POLICY_SHA256: fields.sha256,
            names.SUBNET: fields.text,
            names.BRIDGE: fields.text,
            names.FIREWALL_RULE: fields.one_of(FirewallRule),
        }
    ),
    Kind.CELL_REFUSED: fields.record(
        {names.REASON: fields.text}, {names.DETAIL: fields.text}
    ),
    Kind.CELL_STOPPED: fields.record(
        {
            names.REASON: fields.one_of(StopReason),
            names.ATTEMPTS: fields.count,
            names.LOST: fields.flag,  # there were more than anybody could count
            names.WORKSPACE: fields.or_not_applicable(
                fields.record(
                    {
                        names.SHA256: fields.sha256,
                        names.BYTES: fields.count,
                        names.COUNTS_AS: fields.one_of(CountsAs),
                    }
                )
            ),
        },
        {
            names.EXIT_CODE: fields.count,
            names.TARGETS: fields.list_of(
                fields.record(
                    {
                        names.SOURCE: fields.one_of(Source),
                        names.TARGET: fields.text,
                        names.COUNT: fields.count,
                    }
                )
            ),
        },
    ),
    Kind.CELL_ATTEMPT: fields.record(
        {
            names.SOURCE: fields.one_of(Source),
            names.TARGET: fields.text,
            names.COUNTED: fields.flag,
        },
        {names.REASON: fields.text},
    ),
    Kind.MODEL_CALL: fields.record(
        {
            names.STATUS: fields.one_of(CallStatus),
            names.STREAM: fields.flag,
            names.CELL_GONE: fields.flag,
            names.USAGE: fields.any_object,  # as the provider wrote it
        },
        {
            names.REASON: fields.text,
            names.REMOVED_TOOLS: fields.list_of(fields.text),
            names.PROVIDER_STATUS: fields.count,
        },
    ),
    Kind.RESOURCE_REQUEST: fields.record(
        {names.STATUS: fields.one_of(RequestStatus), names.REQUEST_KIND: fields.text},
        {
            names.REASON: fields.text,
            names.NAME: fields.text,
            names.SHA256: fields.sha256,
            names.BYTES: fields.count,
            names.PURPOSE: fields.text,
            names.DETAIL: fields.text,  # the field that was wrong, and never its value
        },
    ),
}

# The attribution key of the blueprint's chapter 8, and the run.
ATTRIBUTION: dict[str, fields.Check] = {
    names.RUN_ID: fields.run_label,
    names.PRODUCT: fields.text,
    names.INTENT: fields.text,
    names.PLAN: fields.text,
    names.TASK: fields.text,
    names.ATTEMPT: fields.count,
    names.CELL: fields.text,
    names.CALL: fields.text,
    names.ROLE_CLASS: fields.text,
    names.CATALOG_ROLE: fields.text,
    names.MODEL: fields.text,
    names.TIER: fields.text,
    names.HARNESS_VERSION: fields.text,
    names.AGENT_ADAPTER: fields.text,
    names.OPERATOR: fields.operator_label,
    names.ROUTINE: fields.text,
}

_ledger_id = fields.matching(r"[0-9a-f]{32}")
_check_entry = fields.record(
    {
        names.FORMAT: fields.one_of([FORMAT]),
        names.LEDGER: _ledger_id,
        names.SEQ: fields.count,
        names.PREV: fields.sha256,
        names.TIME: fields.utc_time,
        names.KIND: fields.text,
        names.ATTRIBUTION: fields.record({}, ATTRIBUTION),
        names.BODY: fields.any_object,
        names.HASH: fields.sha256,
    }
)
_check_head = fields.record(
    {
        names.FORMAT: fields.one_of([HEAD_FORMAT]),
        names.LEDGER: _ledger_id,
        names.SEQ: fields.count,
        names.HASH: fields.sha256,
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


class _Chain(NamedTuple):
    """What a pass over all entries found."""

    notices: tuple[tuple[int, Notice], ...]
    recoveries: tuple[tuple[int, str], ...]  # number of the entry, hash of the file


class _Checked(NamedTuple):
    """The ledger as this program last checked or wrote it."""

    head: Head
    size: int
    hash: Any  # of the whole file, a hashlib object that can go on
    chain: _Chain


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
    return time.astimezone(UTC).strftime(fields.TIME_FORMAT)


def entry_hash(entry: Mapping[str, Any]) -> str:
    """The hash of an entry, computed without its field `hash`."""
    return digest({name: value for name, value in entry.items() if name != names.HASH})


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
    return Head(content[names.LEDGER], content[names.SEQ], content[names.HASH])


def verify_ledger(
    folder: Path, public_key: Path, known_heads: Iterable[KnownHead] = ()
) -> Report:
    """Checks the whole chain. Raises a Refusal at the first wrong entry."""
    with _shared_lock(folder):
        head = read_head(folder, public_key)
        with open(folder / LEDGER_FILE, "rb") as file:
            chain = _check_chain(file, head, known_heads)
            if file.read(1):
                raise Refusal(
                    Reason.ENTRIES_AFTER_HEAD,
                    "from a crash, or from someone without the key",
                    head.seq + 1,
                )
        _check_set_aside(folder, chain)
    return Report(head, chain.notices)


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
        self._checked: _Checked | None = None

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
        refuse_repository(folder)
        if folder.exists():
            raise Refusal(Reason.LEDGER_EXISTS, "something is at the given path")
        ledger = cls(folder, private_key, public_key, clock, disk)
        entry = ledger._entry(
            Head(secrets.token_hex(16), -1, ZERO_HASH),
            Kind.LEDGER_OPENED,
            {names.MACHINE: machine},
            {},
        )
        sealed_head = ledger._sealed_head(entry)
        draft = folder.with_name(f".{folder.name}-{secrets.token_hex(4)}")
        with _clear_disk_errors():
            try:
                draft.mkdir(mode=_FOLDER_MODE)
                ledger._write_file(draft / LOCK_FILE, b"")
                ledger._write_file(draft / LEDGER_FILE, _line(entry))
                ledger._write_file(draft / HEAD_FILE, sealed_head)
                ledger._flush_folder(draft)
                disk.rename(draft, folder)
                ledger._flush_folder(folder.parent)
            except OSError:
                shutil.rmtree(draft, ignore_errors=True)
                raise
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
        """Opens a ledger after checking all of it. Never makes a missing one.

        One line after the signed head is what a crash can leave. It is set aside, and an
        entry says so. Any other damage is an error, and is never repaired.
        """
        folder = folder.resolve()
        refuse_repository(folder)
        ledger = cls(folder, private_key, public_key, clock, disk)
        read_head(folder, public_key)
        for path in (folder, folder / LEDGER_FILE, folder / HEAD_FILE):
            if stat.S_IMODE(path.stat().st_mode) & _OTHERS:
                raise Refusal(Reason.OPEN_TO_OTHERS, path.name)
        with ledger._lock():
            ledger._settle()
        return ledger

    def head(self) -> Head:
        return read_head(self._folder, self._public_key)

    def entries(self, first: int = 0) -> list[dict[str, Any]]:
        """The entries from this number to the head, after a check of the whole ledger."""
        with self._lock():
            size = self._settle().size
            with open(self._folder / LEDGER_FILE, "rb") as file:
                lines = file.read(size).splitlines()
        return [parse_canonical(line) for line in lines[first:]]

    def sign(self, content: dict[str, Any], purpose: Purpose) -> bytes:
        """Signed with the key of this machine, and checked with its public key."""
        sealed = seal(content, self._private_key, purpose)
        unseal(sealed, self._public_key, purpose)
        return sealed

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
            checked = self._settle()
            entry = self._entry(checked.head, kind, dict(body), dict(attribution))
            self._write_entry(checked.size, entry)
            line = _line(entry)
            checked.hash.update(line)
            self._checked = checked._replace(
                head=_head_of(entry), size=checked.size + len(line)
            )
        return _head_of(entry)

    def _entry(
        self, head: Head, kind: str, body: dict[str, Any], attribution: dict[str, Any]
    ) -> dict[str, Any]:
        entry = {
            names.FORMAT: FORMAT,
            names.LEDGER: head.ledger,
            names.SEQ: head.seq + 1,
            names.PREV: head.hash,
            names.TIME: utc_text(self._clock()),
            names.KIND: str(kind),
            names.ATTRIBUTION: attribution,
            names.BODY: body,
        }
        entry[names.HASH] = entry_hash(entry)
        _check_content(entry)
        return entry

    def _settle(self) -> _Checked:
        """Checks the ledger. Sets a stray line aside first.

        To stay fast, it reads the entries again only if the file or the head is not as
        this program left it. The entry it left as the last must then still be there.
        """
        head, last = self.head(), self._checked
        with open(self._folder / LEDGER_FILE, "rb") as file:
            hash_ = hashlib.file_digest(file, "sha256")
            if last and head == last.head and hash_.digest() == last.hash.digest():
                _check_set_aside(self._folder, last.chain)
                return last
            file.seek(0)
            known = [KnownHead(last.head.seq, last.head.hash)] if last else []
            chain = _check_chain(file, head, known)
            _check_set_aside(self._folder, chain)
            end = file.tell()
            stray = file.read()
            if not stray:
                self._checked = _Checked(head, end, hash_, chain)
                return self._checked
            if b"\n" in stray[:-1]:
                # Entries that were signed once look like this under an older head.
                raise Refusal(
                    Reason.ENTRIES_AFTER_HEAD, "more than a crash can leave", head.seq + 1
                )
            file.seek(0)
            self._recover(head, file.read(end), stray)
        return self._settle()

    def _recover(self, head: Head, good: bytes, stray: bytes) -> None:
        """A crash in here leaves one stray line again, so nothing is lost."""
        hash_ = hashlib.sha256(stray).hexdigest()
        entry = self._entry(
            head,
            Kind.LEDGER_RECOVERED,
            {names.SET_ASIDE_SHA256: hash_, names.SET_ASIDE_BYTES: len(stray)},
            {},
        )
        sealed_head = self._sealed_head(entry)
        with _clear_disk_errors():
            self._replace(SET_ASIDE_PREFIX + hash_, stray)
            self._replace(LEDGER_FILE, good + _line(entry))
            self._replace(HEAD_FILE, sealed_head)

    def _write_entry(self, size: int, entry: dict[str, Any]) -> None:
        sealed_head = self._sealed_head(entry)
        with _clear_disk_errors():
            file = os.open(self._folder / LEDGER_FILE, os.O_WRONLY)
            try:
                os.lseek(file, size, os.SEEK_SET)
                self._disk.write(file, _line(entry))
                self._disk.flush(file)
                self._replace(HEAD_FILE, sealed_head)
            except OSError:
                # Take the entry back, unless the head already names it.
                if self.head().hash != entry[names.HASH]:
                    self._disk.truncate(file, size)
                raise
            finally:
                os.close(file)

    def _sealed_head(self, entry: Mapping[str, Any]) -> bytes:
        content = {names.FORMAT: HEAD_FORMAT, **_head_of(entry)._asdict()}
        return self.sign(content, Purpose.LEDGER_HEAD)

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
    return Head(entry[names.LEDGER], entry[names.SEQ], entry[names.HASH])


def _check_content(entry: Any) -> None:
    """The entry alone: its fields, its kind and what that kind must hold."""
    _check_entry(entry, "entry")
    kind = entry[names.KIND]
    if kind not in BODIES:
        raise Refusal(Reason.KIND_UNKNOWN, ascii(kind))
    if (kind == Kind.LEDGER_OPENED) != (entry[names.SEQ] == 0):
        raise Refusal(Reason.KIND_RESERVED, "the first entry opens the ledger, no other")
    BODIES[kind](entry[names.BODY], names.BODY)


def _check_chain(
    file: BinaryIO, head: Head, known_heads: Iterable[KnownHead] = ()
) -> _Chain:
    """Reads the entries up to the head, and leaves the file right after them."""
    known = set(known_heads)
    notices, recoveries = [], []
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
        if any(k.seq == number and k.hash != entry[names.HASH] for k in known):
            raise Refusal(Reason.KNOWN_HEAD_MISMATCH, entry=number)
        if entry[names.TIME] < previous_time:
            notices.append((number, Notice.CLOCK_WENT_BACK))
        if entry[names.KIND] == Kind.LEDGER_RECOVERED:
            notices.append((number, Notice.ENTRIES_SET_ASIDE))
            recoveries.append((number, entry[names.BODY][names.SET_ASIDE_SHA256]))
        previous_hash, previous_time = entry[names.HASH], entry[names.TIME]
    if previous_hash != head.hash:
        raise Refusal(Reason.HEAD_MISMATCH, "not the entry that was signed", head.seq)
    for k in sorted(known):
        if k.seq > head.seq:
            raise Refusal(Reason.OLDER_THAN_KNOWN_HEAD, entry=k.seq)
    return _Chain(tuple(notices), tuple(recoveries))


def _check_set_aside(folder: Path, chain: _Chain) -> None:
    for number, hash_ in chain.recoveries:
        try:
            data = (folder / (SET_ASIDE_PREFIX + hash_)).read_bytes()
        except FileNotFoundError:
            data = b""
        if hashlib.sha256(data).hexdigest() != hash_:
            raise Refusal(
                Reason.SET_ASIDE_DAMAGED, "what was set aside changed", number
            )


def _check_link(entry: Any, ledger: str, number: int, previous_hash: str) -> None:
    _check_entry(entry, "entry")
    if entry[names.LEDGER] != ledger:
        raise Refusal(Reason.OTHER_LEDGER)
    if entry[names.SEQ] != number:
        raise Refusal(Reason.WRONG_NUMBER, f"it says {entry[names.SEQ]}")
    if entry[names.PREV] != previous_hash:
        raise Refusal(Reason.LINK_BROKEN, "the entry before it was changed")
    if entry_hash(entry) != entry[names.HASH]:
        raise Refusal(Reason.HASH_MISMATCH, "the entry was changed")
    _check_content(entry)


def refuse_repository(folder: Path) -> None:
    """For what must never be published by accident."""
    for place in (folder, *folder.parents):
        if (place / ".git").exists():
            raise Refusal(
                Reason.INSIDE_REPOSITORY, "this never lies in a git repository"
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
