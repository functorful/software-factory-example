"""A door for one cell: it listens on the address of the cell's own network."""

import socket
import threading
from collections.abc import Callable, Mapping
from typing import Any, NamedTuple

from control_plane.evidence.ledger import Source

_IP_BOUND_IF = 25  # macOS
_MOST_AT_ONCE = 32


class Visitor(NamedTuple):
    """The cell behind a door, as the control plane knows it."""

    cell: str
    attribution: Mapping[str, Any]
    models: frozenset[str]
    # Who saw it, the target, the reason, and whether it counts towards the limit.
    tried: Callable[[Source, str, str, bool], None]


def tie_to_bridge(door: socket.socket, bridge: str) -> None:
    """Only packets that came in there arrive. A sender's address can be forged."""
    door.setsockopt(socket.IPPROTO_IP, _IP_BOUND_IF, socket.if_nametoindex(bridge))


class Listener:
    """Hands each connection to a thread of its own, if it comes from the one sender."""

    def __init__(
        self,
        address: str,
        port: int,
        bridge: str,
        sender: str,
        serve: Callable[[socket.socket], None],
    ) -> None:
        self._sender = sender
        self._serve = serve
        self._free = threading.BoundedSemaphore(_MOST_AT_ONCE)
        self._door = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            self._door.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            tie_to_bridge(self._door, bridge)
            self._door.bind((address, port))
            self._door.listen(_MOST_AT_ONCE)
        except OSError:
            self._door.close()
            raise
        self.port: int = self._door.getsockname()[1]
        threading.Thread(target=self._accept, daemon=True).start()

    def close(self) -> None:
        """Nobody new comes in. Who is inside is served to the end."""
        try:
            self._door.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass  # not connected, which is normal for a door
        self._door.close()

    def _accept(self) -> None:
        while True:
            try:
                connection, (address, _) = self._door.accept()
            except OSError:
                return  # closed
            if address != self._sender or not self._free.acquire(blocking=False):
                connection.close()
                continue
            threading.Thread(target=self._run, args=(connection,), daemon=True).start()

    def _run(self, connection: socket.socket) -> None:
        try:
            with connection:
                self._serve(connection)
        except OSError:
            pass  # the cell went away
        finally:
            self._free.release()
