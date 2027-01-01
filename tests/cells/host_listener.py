"""A listener on every address of this machine. It stands for all services of the host.

What arrives here is our own record. What a hostile script says about itself is not.
"""

import selectors
import socket
import threading
from typing import NamedTuple

from control_plane.cells.cell import hears_itself, listen_everywhere

GROUP = "239.255.77.77"  # a multicast group for use inside one organisation
_MOST = 200


class Hit(NamedTuple):
    protocol: str
    words: str  # what the sender wrote: the way it tried


class HostListener:
    def __init__(self) -> None:
        self._hits: list[Hit] = []
        self._lock = threading.Lock()
        self._udp: list[socket.socket] = []
        while not self._open():
            pass  # somebody has the port, so the next one
        self._select = selectors.DefaultSelector()
        for door in (self._tcp, *self._udp):
            self._select.register(door, selectors.EVENT_READ)
        self._closed = False
        self._thread = threading.Thread(target=self._listen, daemon=True)
        self._thread.start()

    def _open(self) -> bool:
        """One port for TCP and UDP, on every address."""
        self._tcp = listen_everywhere()
        self.port: int = self._tcp.getsockname()[1]
        try:
            if hears_itself(self._tcp):
                for family, address in ((socket.AF_INET, ""), (socket.AF_INET6, "::")):
                    self._udp.append(self._datagrams(family, address))
                return True
        except OSError:
            pass
        for door in (self._tcp, *self._udp):
            door.close()
        self._udp.clear()
        return False

    def join(self, address: str) -> None:
        """Hears the group on the interface with this address too."""
        member = socket.inet_aton(GROUP) + socket.inet_aton(address)
        try:  # the bridge of an earlier cell can have had the same address
            self._udp[0].setsockopt(socket.IPPROTO_IP, socket.IP_DROP_MEMBERSHIP, member)
        except OSError:
            pass  # it was not in the group
        self._udp[0].setsockopt(socket.IPPROTO_IP, socket.IP_ADD_MEMBERSHIP, member)

    def hits(self) -> set[Hit]:
        with self._lock:
            return set(self._hits)

    def close(self) -> None:
        self._closed = True
        self._thread.join()
        for door in (self._tcp, *self._udp):
            door.close()
        self._select.close()

    def _datagrams(self, family: int, address: str) -> socket.socket:
        door = socket.socket(family, socket.SOCK_DGRAM)
        if family == socket.AF_INET6:
            door.setsockopt(socket.IPPROTO_IPV6, socket.IPV6_V6ONLY, 1)
        try:
            door.bind((address, self.port))
        except OSError:
            door.close()
            raise
        return door

    def _listen(self) -> None:
        while not self._closed:
            for key, _ in self._select.select(0.1):
                if key.fileobj is self._tcp:
                    connection, _ = self._tcp.accept()
                    threading.Thread(
                        target=self._read, args=(connection,), daemon=True
                    ).start()
                else:
                    self._add("udp", key.fileobj.recv(2048))

    def _read(self, connection: socket.socket) -> None:
        with connection:
            connection.settimeout(1)
            try:
                data = connection.recv(2048)
            except OSError:
                data = b""
            self._add("tcp", data)

    def _add(self, protocol: str, data: bytes) -> None:
        with self._lock:
            if len(self._hits) < _MOST:
                self._hits.append(Hit(protocol, data[:80].decode("ascii", "replace")))
