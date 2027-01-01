"""A name server that logs every name and answers none.

It listens on a port of its own, because port 53 belongs to the system. The guard in the
cell sends questions here.
"""

import socket
import struct
import threading

from control_plane.evidence.ledger import Source
from control_plane.wire.errors import DoorRefusal
from control_plane.wire.http import Deadline
from control_plane.wire.listen import Listener, Visitor

LOOKED_UP = "name-looked-up"
NO_QUESTION = "not a question"

_HEAD = 12
_MOST_NAME = 255
_SECONDS = 5
_MOST_KNOWN = 10_000
_IP_PKTINFO = 26  # macOS: where a packet came in
_PACKET_INFO = struct.Struct("I4s4s")  # the interface, and two addresses


class NameServer:
    def __init__(
        self, address: str, port: int, bridge: str, sender: str, visitor: Visitor
    ) -> None:
        self._sender = sender
        self._bridge = socket.if_nametoindex(bridge)
        self._visitor = visitor
        self._known: set[str] = set()
        self._lock = threading.Lock()
        self._door = Listener(
            address, port, bridge, sender, self._serve,
            lambda target, reason: visitor.tried(Source.NAMES, target, reason, False),
        )
        self.port = self._door.port
        self._socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            self._socket.setsockopt(socket.IPPROTO_IP, _IP_PKTINFO, 1)
            self._socket.bind((address, self.port))
        except OSError:
            self.close()
            raise
        threading.Thread(target=self._listen, daemon=True).start()

    def close(self) -> None:
        self._door.close()
        try:
            self._socket.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass  # not connected, which is normal here
        self._socket.close()

    def _listen(self) -> None:
        """Looks at each packet, because tying the socket does not keep others out."""
        room = socket.CMSG_SPACE(_PACKET_INFO.size)
        while True:
            try:
                data, extra, _, sender = self._socket.recvmsg(65536, room)
            except OSError:
                return  # closed
            came_in = [
                _PACKET_INFO.unpack(value)[0]
                for level, kind, value in extra
                if (level, kind) == (socket.IPPROTO_IP, _IP_PKTINFO)
            ]
            if came_in == [self._bridge] and sender[0] == self._sender:
                self._log(data)

    def _serve(self, connection: socket.socket) -> None:
        """Over TCP the length comes first. What came is logged, also if more was promised."""
        deadline = Deadline(_SECONDS)
        data = b""
        try:
            while len(data) < 2 or len(data) < 2 + int.from_bytes(data[:2]):
                connection.settimeout(deadline.left())
                part = connection.recv(4096)
                if not part:
                    break
                data += part
        except (OSError, DoorRefusal):
            pass  # too slow, or gone
        self._log(data[2:])

    def _log(self, data: bytes) -> None:
        name = _name_in(data)
        with self._lock:
            new = name not in self._known
            if len(self._known) < _MOST_KNOWN:
                self._known.add(name)
        self._visitor.tried(Source.NAMES, name, LOOKED_UP, new)


def _name_in(data: bytes) -> str:
    """The name in the first question, with everything unusual made harmless."""
    labels, at = [], _HEAD
    while at < len(data) and data[at]:
        size = data[at]
        label = data[at + 1 : at + 1 + size]
        if size > 63 or len(label) < size:
            return NO_QUESTION
        labels.append(label)
        at += 1 + size
    if at + 5 > len(data) or not labels:
        return NO_QUESTION
    name = b".".join(labels)[:_MOST_NAME]
    return "".join(chr(b) if 0x21 <= b <= 0x7E else f"\\x{b:02x}" for b in name)
