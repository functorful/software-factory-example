"""A door for one cell: it listens on the address of the cell's own network."""

import socket
import threading
from collections.abc import Callable, Mapping
from typing import Any, NamedTuple

from control_plane.evidence.ledger import Source
from control_plane.wire.errors import DoorReason

_IP_BOUND_IF = 25  # macOS
MOST_AT_ONCE = 32
CONNECTION = "a connection"


class Visitor(NamedTuple):
    """The cell behind a door, as the control plane knows it."""

    cell: str
    attribution: Mapping[str, Any]
    models: frozenset[str]
    # Who saw it, the target, the reason, and whether it counts towards the limit.
    tried: Callable[[Source, str, str, bool], None]


def tie_to_bridge(door: socket.socket, bridge: str) -> None:
    """No connection comes about over another interface: the answers cannot get there.

    This is for TCP. A UDP socket still hears packets that came in elsewhere.
    """
    door.setsockopt(socket.IPPROTO_IP, _IP_BOUND_IF, socket.if_nametoindex(bridge))


class Listener:
    """Hands each connection to a thread of its own, if it comes from the one sender.

    `turned_away` hears of every other one: what it was, and why it was closed.
    """

    def __init__(
        self,
        address: str,
        port: int,
        bridge: str,
        sender: str,
        serve: Callable[[socket.socket], None],
        turned_away: Callable[[str, DoorReason], None],
    ) -> None:
        self._sender = sender
        self._serve = serve
        self._turned_away = turned_away
        self._free = threading.BoundedSemaphore(MOST_AT_ONCE)
        self._inside: set[socket.socket] = set()
        self._closed = False
        self._lock = threading.Lock()
        self._door = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            self._door.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            tie_to_bridge(self._door, bridge)
            self._door.bind((address, port))
            self._door.listen(MOST_AT_ONCE)
        except OSError:
            self._door.close()
            raise
        self.port: int = self._door.getsockname()[1]
        threading.Thread(target=self._accept, daemon=True).start()

    def close(self) -> None:
        """Nobody new comes in, and who is inside is cut off.

        A cell that was killed says no goodbye. Without this, the other side would go on
        sending to it and believe that it is still there.
        """
        with self._lock:
            self._closed = True
            for connection in (self._door, *self._inside):
                try:
                    connection.shutdown(socket.SHUT_RDWR)
                except OSError:
                    pass  # not connected, which is normal for a door
        self._door.close()

    def _accept(self) -> None:
        while True:
            try:
                connection, (address, _) = self._door.accept()
            except OSError:
                return  # closed
            if address != self._sender:
                connection.close()
                target = f"{CONNECTION} from {address}"
                self._turned_away(target, DoorReason.SENDER_NOT_ALLOWED)
                continue
            if not self._free.acquire(blocking=False):
                connection.close()
                self._turned_away(CONNECTION, DoorReason.TOO_MUCH_AT_ONCE)
                continue
            threading.Thread(target=self._run, args=(connection,), daemon=True).start()

    def _run(self, connection: socket.socket) -> None:
        try:
            with connection:
                with self._lock:
                    if self._closed:
                        return
                    self._inside.add(connection)
                try:
                    self._serve(connection)
                finally:
                    with self._lock:
                        self._inside.discard(connection)
        except OSError:
            pass  # the cell went away
        finally:
            self._free.release()
