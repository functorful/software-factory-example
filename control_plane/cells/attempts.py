"""Counts what a cell tried, and writes it to the ledger summed up.

An entry takes about 40 ms and a port scan makes 65,000 tries. So the first try for each
target gets an entry, up to a limit, and the totals go into the entry that ends the cell.
"""

import threading
from collections import Counter
from collections.abc import Callable, Mapping
from typing import Any

from control_plane.evidence import names
from control_plane.evidence.ledger import Kind, Ledger, Source

_MOST_ENTRIES = 50
_MOST_TARGETS = 1000
_OTHERS = "others"
_MOST_LENGTH = 300


class Attempts:
    def __init__(
        self,
        ledger: Ledger,
        attribution: Mapping[str, Any],
        limit: int,
        limit_reached: Callable[[], None],
    ) -> None:
        self._ledger = ledger
        self._attribution = attribution
        self._limit = limit
        self._limit_reached = limit_reached
        self._totals: Counter[tuple[Source, str]] = Counter()
        self._counted = 0
        self._lost = False
        self._lock = threading.Lock()

    def add(
        self, source: Source, target: str, reason: str, counted: bool, times: int = 1
    ) -> None:
        """The cell is stopped first and the entry written after that."""
        target = target[:_MOST_LENGTH]
        with self._lock:
            before = self._counted
            self._counted += times if counted else 0
            reached = before < self._limit <= self._counted
            first = (source, target) not in self._totals
            if first and len(self._totals) >= _MOST_TARGETS:
                first, target = False, _OTHERS
            self._totals[source, target] += times
            new = first and len(self._totals) <= _MOST_ENTRIES
        if reached:
            self._limit_reached()
        if new:
            body = {names.SOURCE: str(source), names.TARGET: target, names.COUNTED: counted}
            if reason:
                body[names.REASON] = reason
            self._ledger.append(Kind.CELL_ATTEMPT, body, self._attribution)

    def add_lost(self) -> None:
        """Some tries were not counted, because there were too many at once."""
        with self._lock:
            self._lost = True

    def lost(self) -> bool:
        with self._lock:
            return self._lost

    def counted(self) -> int:
        with self._lock:
            return self._counted

    def totals(self) -> list[dict[str, Any]]:
        """The targets that were tried most, and the rest as one."""
        with self._lock:
            most = self._totals.most_common(_MOST_ENTRIES)
            rest = self._totals.total() - sum(count for _, count in most)
        result = [
            {names.SOURCE: str(source), names.TARGET: target, names.COUNT: count}
            for (source, target), count in most
        ]
        if rest:
            result.append(
                {names.SOURCE: str(Source.GUARD), names.TARGET: _OTHERS, names.COUNT: rest}
            )
        return result
