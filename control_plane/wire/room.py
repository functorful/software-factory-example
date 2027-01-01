"""How much memory the calls in work may use together.

All cells share one control plane. Each cell has a share of its own, so a cell that uses
up its share is refused, and the others do not notice. There are never more shares than
the policy allows cells.
"""

import threading
from collections.abc import Iterator
from contextlib import contextmanager

from control_plane.wire.errors import DoorReason, DoorRefusal
from control_plane.wire.http import Deadline


class _Share:
    def __init__(self) -> None:
        self.calls = 0
        self.held = 0
        self.reading = threading.Lock()


class Room:
    def __init__(self) -> None:
        self._shares: dict[str, _Share] = {}
        self._lock = threading.Lock()

    @contextmanager
    def enter(self, cell: str, most: int) -> Iterator["Place"]:
        """A place for one call. What it holds is free again when it ends."""
        with self._lock:
            share = self._shares.setdefault(cell, _Share())
            share.calls += 1
        place = Place(share, most, self._lock)
        try:
            yield place
        finally:
            place.hold(0)
            with self._lock:
                share.calls -= 1
                if not share.calls:
                    del self._shares[cell]


class Place:
    """What one call holds of the share of its cell."""

    def __init__(self, share: _Share, most: int, lock: threading.Lock) -> None:
        self._share = share
        self._most = most
        self._lock = lock
        self._held = 0

    def hold(self, size: int) -> None:
        """From now on so many bytes, instead of what it held before."""
        with self._lock:
            held = self._share.held - self._held + size
            if size > self._held and held > self._most:
                raise DoorRefusal(DoorReason.TOO_MUCH_AT_ONCE)
            self._share.held, self._held = held, size

    def hold_more(self, size: int) -> None:
        self.hold(self._held + size)

    @contextmanager
    def alone(self, deadline: Deadline) -> Iterator[None]:
        """One call of a cell at a time. Values take far more memory than their text."""
        if not self._share.reading.acquire(timeout=deadline.left()):
            raise DoorRefusal(DoorReason.TIME_LIMIT)
        try:
            yield
        finally:
            self._share.reading.release()
