"""What the first program in a cell says, one JSON line for each event.

A cell that has broken its guard can write here too. So every line is checked like
something from an enemy, and a line that is not right ends the cell.
"""

import json
from collections.abc import Callable
from typing import Any

WAITING, PROBED, GUARDED, OPENED = "waiting", "probed", "guarded", "opened"
BLOCKED, ENDED = "blocked", "ended"

_MOST_ITEMS = 200
_MOST_TEXT = 100
_MOST_COUNT = 10**9
_LAST_PORT = 65535
_LAST_CODE = 255


def read(line: bytes) -> dict[str, Any]:
    """The event, or a ValueError."""
    try:
        event = json.loads(line)
    except RecursionError:
        raise ValueError("too deep") from None
    if not isinstance(event, dict) or not isinstance(event.get("event"), str):
        raise ValueError("no event")
    details = _DETAILS.get(event["event"])
    if details is None or event.keys() != {"event", *details}:
        raise ValueError("unknown event")
    if not all(check(event[name]) for name, check in details.items()):
        raise ValueError("wrong details")
    return event


def _text(value: Any) -> bool:
    return (
        isinstance(value, str) and len(value) <= _MOST_TEXT
        and value.isascii() and value.isprintable()
    )


def _number(least: int, most: int) -> Callable[[Any], bool]:
    return lambda value: type(value) is int and least <= value <= most


def _flag(value: Any) -> bool:
    return type(value) is bool


def _items(value: Any) -> bool:
    checks = (_text, _text, _number(0, _LAST_PORT), _number(1, _MOST_COUNT))
    return isinstance(value, list) and len(value) <= _MOST_ITEMS and all(
        isinstance(item, list) and len(item) == len(checks)
        and all(check(part) for check, part in zip(checks, item))
        for item in value
    )


def _texts(value: Any) -> bool:
    return isinstance(value, list) and all(map(_text, value))


_DETAILS: dict[str, dict[str, Callable[[Any], bool]]] = {
    WAITING: {},
    PROBED: {"reached": _texts, "gateway": _flag},
    GUARDED: {},
    OPENED: {},
    BLOCKED: {"items": _items, "more": _number(0, _MOST_COUNT), "lost": _flag},
    ENDED: {"code": _number(0, _LAST_CODE)},
}
