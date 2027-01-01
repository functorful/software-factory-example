"""A gateway, broker or name server with a door on this machine, and no cell."""

import json
import socket
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any, NamedTuple

from control_plane.evidence import names
from control_plane.evidence.canonical import parse
from control_plane.evidence.ledger import LEDGER_FILE, Ledger, Source
from control_plane.wire.listen import Visitor
from tests.evidence.support import EvidenceTest, make_key, public
from tests.gateway.provider import MODEL

HOME = "127.0.0.1"
LOOPBACK = "lo0"
CELL = "cell-1"
TASK = "task-1"
SECONDS = 20


class Reply(NamedTuple):
    status: int
    headers: str
    body: bytes

    def json(self) -> Any:
        return json.loads(self.body)

    @property
    def reason(self) -> str:
        """The code at the start of an error's message."""
        return self.json()["error"]["message"].split(":")[0]


class Tried(NamedTuple):
    source: Source
    target: str
    reason: str
    counted: bool


class DoorTest(EvidenceTest):
    def setUp(self) -> None:
        super().setUp()
        key = make_key(self.folder)
        self.place = self.folder / "ledger"
        self.ledger = Ledger.create(self.place, key, public(key), "machine-1")
        self.tried: list[Tried] = []
        self.visitor = Visitor(
            cell=CELL,
            attribution={names.CELL: CELL, names.TASK: TASK},
            models=frozenset({MODEL}),
            tried=lambda *what: self.tried.append(Tried(*what)),
        )

    def turned_away(self, source: Source) -> Callable[[str, str], None]:
        return lambda target, reason: self.visitor.tried(source, target, reason, False)

    def bodies(self, kind: str) -> list[dict[str, Any]]:
        return [entry[names.BODY] for entry in self.entries(kind)]

    def entries(self, kind: str) -> list[dict[str, Any]]:
        lines = Path(self.place / LEDGER_FILE).read_bytes().splitlines()
        return [e for e in map(parse, lines) if e[names.KIND] == kind]

    def wait_for(self, what: Callable[[], Any]) -> Any:
        end = time.monotonic() + SECONDS
        while time.monotonic() < end:
            if found := what():
                return found
            time.sleep(0.01)
        return self.fail("it did not happen in time")


def talk(port: int, data: bytes) -> Reply:
    """Sends exactly these bytes, and reads until the door is closed."""
    with socket.create_connection((HOME, port), timeout=SECONDS) as door:
        try:
            door.sendall(data)
        except OSError:
            pass  # closed before it had read everything
        return read_reply(door)


def read_reply(door: socket.socket) -> Reply:
    data = b""
    while True:
        try:
            part = door.recv(65536)
        except ConnectionResetError:
            break
        if not part:
            break
        data += part
    head, _, body = data.partition(b"\r\n\r\n")
    if b"transfer-encoding: chunked" in head.lower():
        body = _unchunk(body)
    lines = head.decode().split("\r\n")
    return Reply(int(lines[0].split()[1]), "\n".join(lines[1:]).lower(), body)


def _unchunk(data: bytes) -> bytes:
    result = b""
    while data:
        size, _, data = data.partition(b"\r\n")
        length = int(size or b"0", 16)
        if length == 0:
            return result + (b"[more after the end]" if data.strip() else b"")
        result, data = result + data[:length], data[length + 2 :]
    return result + b"[cut]"


def post(target: str, body: bytes, headers: dict[str, str], port: int) -> bytes:
    lines = {"host": f"{HOME}:{port}", "content-length": str(len(body)), **headers}
    head = "".join(f"{name}: {value}\r\n" for name, value in lines.items() if value)
    return f"POST {target} HTTP/1.1\r\n{head}\r\n".encode() + body
