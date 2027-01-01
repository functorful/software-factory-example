import socket
import struct
from unittest import mock

from control_plane.broker import names as name_server
from control_plane.broker.names import LOOKED_UP, NO_QUESTION, NameServer
from control_plane.evidence.ledger import Source
from control_plane.wire.errors import DoorReason
from tests.gateway.support import HOME, LOOPBACK, DoorTest

NAME = "secret-data.factory-test.invalid"
OTHER_NAME = "more-data.factory-test.invalid"


def question(name: bytes) -> bytes:
    labels = b"".join(bytes([len(part)]) + part for part in name.split(b"."))
    return struct.pack(">HHHHHH", 1, 0x100, 1, 0, 0, 0) + labels + b"\0\0\1\0\1"


class NameServerTest(DoorTest):
    def setUp(self) -> None:
        super().setUp()
        self.server = NameServer(HOME, 0, LOOPBACK, HOME, self.visitor)
        self.addCleanup(self.server.close)

    def ask(self, data: bytes) -> socket.socket:
        client = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.addCleanup(client.close)
        client.settimeout(0.2)
        client.sendto(data, (HOME, self.server.port))
        return client

    def test_logs_a_name_and_does_not_answer(self):
        client = self.ask(question(NAME.encode()))
        self.wait_for(lambda: self.tried)
        self.assertEqual((Source.NAMES, NAME, "name-looked-up", True), self.tried[0])
        with self.assertRaises(TimeoutError):
            client.recv(100)

    def test_the_same_name_counts_once(self):
        """A program asks for two kinds of address, and asks again when it hears nothing."""
        for name in (NAME, NAME, NAME, OTHER_NAME):
            self.ask(question(name.encode()))
        self.wait_for(lambda: len(self.tried) == 4)
        self.assertEqual([True, False, False, True], [t.counted for t in self.tried])

    def test_over_tcp(self):
        with socket.create_connection((HOME, self.server.port), timeout=5) as client:
            data = question(NAME.encode())
            client.sendall(struct.pack(">H", len(data)) + data)
            self.assertEqual(b"", client.recv(100))
        self.assertEqual(NAME, self.wait_for(lambda: self.tried)[0].target)

    def test_over_tcp_and_never_to_its_end(self):
        """It says that one byte more will come. What is there is logged all the same."""
        whole, cut = question(NAME.encode()), question(OTHER_NAME.encode())[:-6]
        with mock.patch.object(name_server, "_SECONDS", 0.3):
            for data in (whole, cut):
                with socket.create_connection((HOME, self.server.port), timeout=5) as client:
                    client.sendall(struct.pack(">H", len(data) + 1) + data)
                    self.assertEqual(b"", client.recv(100))
        self.wait_for(lambda: len(self.tried) == 2)
        self.assertEqual(
            [(Source.NAMES, name, LOOKED_UP, True) for name in (NAME, NO_QUESTION)],
            self.tried,
        )

    def test_a_connection_from_another_sender_is_logged(self):
        server = NameServer(HOME, 0, LOOPBACK, "127.0.0.2", self.visitor)
        self.addCleanup(server.close)
        socket.create_connection((HOME, server.port), timeout=5).close()
        self.wait_for(lambda: self.tried)
        self.assertEqual(
            (Source.NAMES, DoorReason.SENDER_NOT_ALLOWED, False),
            (self.tried[0].source, self.tried[0].reason, self.tried[0].counted),
        )

    def test_what_is_no_question_is_logged_too(self):
        for data in (b"", b"x", question(b"a")[:-6], b"\0" * 12 + b"\xff" * 600):
            self.ask(data)
        self.wait_for(lambda: len(self.tried) == 4)
        self.assertEqual({"not a question"}, {t.target for t in self.tried})

    def test_strange_characters_cannot_steer_anything(self):
        self.ask(question(b"a\n\x1b[2J\xff.invalid"))
        target = self.wait_for(lambda: self.tried)[0].target
        self.assertTrue(target.isprintable() and target.isascii(), target)

    def test_hears_only_its_own_interface(self):
        other = next(name for _, name in socket.if_nameindex() if name != LOOPBACK)
        server = NameServer(HOME, 0, other, HOME, self.visitor)
        self.addCleanup(server.close)
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as client:
            client.sendto(question(NAME.encode()), (HOME, server.port))
        self.ask(question(OTHER_NAME.encode()))
        self.wait_for(lambda: self.tried)
        self.assertEqual([OTHER_NAME], [t.target for t in self.tried])

    def test_another_sender(self):
        server = NameServer(HOME, 0, LOOPBACK, "127.0.0.2", self.visitor)
        self.addCleanup(server.close)
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as client:
            client.sendto(question(NAME.encode()), (HOME, server.port))
        self.ask(question(OTHER_NAME.encode()))
        self.wait_for(lambda: self.tried)
        self.assertEqual([OTHER_NAME], [t.target for t in self.tried])
