"""JSON from outside, where numbers with a fraction are normal.

The evidence code has its own reader, which refuses them.
"""

import json
from typing import Any, NoReturn

from control_plane.wire.errors import DoorReason, DoorRefusal


def load(data: bytes) -> Any:
    """The value. No name twice in an object, and no number that JSON does not have."""
    try:
        return json.loads(
            data.decode("utf-8"), object_pairs_hook=_object, parse_constant=_no_constant
        )
    except (ValueError, RecursionError):
        raise DoorRefusal(DoorReason.NOT_JSON) from None


def _object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("a name twice")
    return result


def _no_constant(text: str) -> NoReturn:
    raise ValueError(text)
