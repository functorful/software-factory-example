"""Checks that a record has exactly the fields it must have."""

import re
from collections.abc import Callable, Iterable, Mapping
from datetime import datetime
from typing import Any

from control_plane.evidence.errors import Reason, Refusal

NOT_APPLICABLE = "not_applicable"
TIME_FORMAT = "%Y-%m-%dT%H:%M:%S.%fZ"  # always UTC

# Returns if the value is good, and raises a Refusal that names the field if not.
type Check = Callable[[Any, str], None]


def record(required: Mapping[str, Check], optional: Mapping[str, Check] = {}) -> Check:
    """An object with these fields and no others."""
    known = {**required, **optional}

    def check(value: Any, where: str) -> None:
        if not isinstance(value, dict):
            raise Refusal(Reason.FIELD_INVALID, f"{where} is not an object")
        for name in required:
            if name not in value:
                raise Refusal(Reason.FIELD_MISSING, f"{where}.{name}")
        for name, item in value.items():
            if name not in known:
                raise Refusal(Reason.FIELD_UNKNOWN, f"{where}.{name}")
            known[name](item, f"{where}.{name}")

    return check


def matching(pattern: str) -> Check:
    """Text that matches the whole pattern."""
    compiled = re.compile(pattern, re.ASCII)
    return _simple(lambda value: isinstance(value, str) and compiled.fullmatch(value))


def one_of(values: Iterable[str]) -> Check:
    allowed = frozenset(values)
    return _simple(lambda value: isinstance(value, str) and value in allowed)


def list_of(check_item: Check) -> Check:
    """A list with at least one item."""

    def check(value: Any, where: str) -> None:
        if not isinstance(value, list) or not value:
            raise Refusal(Reason.FIELD_INVALID, f"{where} is not a filled list")
        for number, item in enumerate(value):
            check_item(item, f"{where}[{number}]")

    return check


def or_not_applicable(check_value: Check) -> Check:
    """The value, or an object that says why there is none."""
    check_absence = record({NOT_APPLICABLE: text})

    def check(value: Any, where: str) -> None:
        if isinstance(value, dict) and NOT_APPLICABLE in value:
            check_absence(value, where)
        else:
            check_value(value, where)

    return check


def utc_time(value: Any, where: str) -> None:
    """A time that exists, always written the same way."""
    _time_form(value, where)
    try:
        datetime.strptime(value, TIME_FORMAT)
    except ValueError:
        raise Refusal(Reason.FIELD_INVALID, where) from None


def _simple(is_good: Callable[[Any], Any]) -> Check:
    def check(value: Any, where: str) -> None:
        if not is_good(value):
            raise Refusal(Reason.FIELD_INVALID, where)

    return check


text = _simple(lambda value: isinstance(value, str) and value.strip() != "")
file_name = _simple(lambda value: isinstance(value, str) and value != "")
count = _simple(
    lambda value: isinstance(value, int) and not isinstance(value, bool) and value >= 0
)
flag = _simple(lambda value: isinstance(value, bool))
any_object = _simple(lambda value: isinstance(value, dict))
sha256 = matching(r"[0-9a-f]{64}")
_time_form = matching(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{6}Z")
# Labels and never names, because these records can end up in a public repository.
machine_label = matching(r"machine-[1-9][0-9]*")
operator_label = matching(r"operator-[1-9][0-9]*")
run_label = matching(r"[a-z0-9]+(-[a-z0-9]+)*")
