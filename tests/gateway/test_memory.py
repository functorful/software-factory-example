"""Two cells at once send what takes the most memory and time. Both are limited."""

import json
import subprocess
import sys
import threading
from pathlib import Path

from control_plane.wire.errors import DoorReason
from control_plane.wire.http import Limits
from control_plane.wire.strict_json import MOST_VALUES
from tests.evidence.support import EvidenceTest
from tests.gateway.provider import MODEL, Provider
from tests.gateway.support import post, talk
from tests.gateway.test_gateway import HEADERS, KEY, TARGET
from tests.gateway.test_messages import REQUEST

CHILD = Path(__file__).parent / "door_child.py"
FOR_EACH_CELL = 8
MOST_MEMORY = 1536 * 1024 * 1024  # about 1,050 MiB when measured
MOST_DELAY = 1
ONLY_VALUES = b"[],"
WIDE = "\N{GRINNING FACE}".encode()  # one of them makes Python store all text four times as large


def body(values: int) -> bytes:
    """As large as a door allows, with so many values and the rest as text."""
    start = b'{"model":"%s","max_tokens":9,"messages":[],"system":"' % MODEL.encode()
    middle, end = b'","stop_sequences":[', b"[]]}"
    lists = ONLY_VALUES * (values // 2)
    left = Limits().body_bytes - len(start + middle + lists + end)
    return start + WIDE + b"x" * (left - len(WIDE)) + middle + lists + end


class MemoryTest(EvidenceTest):
    def setUp(self) -> None:
        super().setUp()
        provider = Provider()
        self.addCleanup(provider.close)
        key = self.folder / "provider-key"
        key.touch(0o600)
        key.write_text(KEY)
        self.child = subprocess.Popen(
            [sys.executable, "-I", "-S", "-B", str(CHILD), str(self.folder), str(provider.port)],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE,
        )
        self.addCleanup(self.child.__exit__, None, None, None)
        self.addCleanup(self.child.kill)
        self.ports = json.loads(self.child.stdout.readline())

    def test_two_cells_at_once(self):
        only_values = Limits().body_bytes // len(ONLY_VALUES) * 2 - 100
        for values, last in (
            (only_values, DoorReason.TOO_LARGE), (MOST_VALUES - 100, DoorReason.FIELD_INVALID)
        ):
            self.reasons: list[str] = []
            senders = [
                threading.Thread(target=self.send, args=(port, body(values)))
                for port in self.ports for _ in range(FOR_EACH_CELL)
            ]
            for sender in senders:
                sender.start()
            for sender in senders:
                sender.join()
            # Otherwise the worst ones were turned away at the door, and nothing was shown.
            self.assertIn(last, self.reasons)
            self.assertLessEqual(set(self.reasons), {last, DoorReason.TOO_MUCH_AT_ONCE})
        for port in self.ports:  # and afterwards everything is free again
            honest = post(TARGET, json.dumps(REQUEST).encode(), HEADERS, port)
            self.assertEqual(200, talk(port, honest).status)
        found, _ = self.child.communicate(b"\n")
        found = json.loads(found)
        self.seen.append(f"{found['memory'] >> 20} MiB, {found['delay']:.2f} s")
        self.assertLess(found["memory"], MOST_MEMORY)
        self.assertLess(found["delay"], MOST_DELAY)

    def send(self, port: int, data: bytes) -> None:
        try:
            self.reasons.append(talk(port, post(TARGET, data, HEADERS, port)).reason)
        except (OSError, IndexError):
            pass  # turned away before it was all sent


