"""JSON from outside, where numbers with a fraction are normal.

The evidence code has its own reader, which refuses them.

A short text can hold millions of values, and each takes up to about 110 bytes of memory.
So they are counted before they are read. Commas and brackets inside of text count too,
which is far less than the limit for everything that fits into a model.
"""

import json
from typing import Any, NoReturn

from control_plane.wire.errors import DoorReason, DoorRefusal

MOST_DEEP = 100  # far below the depth at which Python gives up
MOST_VALUES = 1_000_000
_BEFORE_A_VALUE = (b",", b"[", b"{")


def load(data: bytes) -> Any:
    """The value. No name twice in an object, and no number that JSON does not have."""
    if sum(map(data.count, _BEFORE_A_VALUE)) > MOST_VALUES:
        raise DoorRefusal(DoorReason.TOO_LARGE, "too many values")
    try:
        value = json.loads(
            data.decode("utf-8"), object_pairs_hook=_object, parse_constant=_no_constant
        )
    except RecursionError:
        raise DoorRefusal(DoorReason.TOO_DEEP) from None
    except ValueError:
        raise DoorRefusal(DoorReason.NOT_JSON) from None
    _refuse_deep(value)
    return value


def _refuse_deep(value: Any) -> None:
    """Goes down level by level, so that it needs no deep calls itself."""
    level = [value]
    for _ in range(MOST_DEEP):
        level = [
            item
            for holder in level if isinstance(holder, (dict, list))
            for item in (holder.values() if isinstance(holder, dict) else holder)
        ]
        if not level:
            return
    raise DoorRefusal(DoorReason.TOO_DEEP)


def _object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("a name twice")
    return result


def _no_constant(text: str) -> NoReturn:
    raise ValueError(text)
