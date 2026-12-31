"""One JSON text per value, and its hash.

The rule is the blueprint's: keys sorted, no spaces, UTF-8, SHA-256. On top of it,
everything that two programs could read differently is refused.
"""

import hashlib
import json
from typing import Any, NoReturn

from control_plane.evidence.errors import Reason, Refusal

# Beyond this, programs that keep numbers as doubles read another number.
MAX_INTEGER = 2**53 - 1


def canonical(value: Any) -> bytes:
    """The one text for this value."""
    try:
        _check(value)
        text = json.dumps(
            value, sort_keys=True, separators=(",", ":"), ensure_ascii=False
        )
    except RecursionError:
        raise Refusal(Reason.NOT_JSON, "nested too deeply") from None
    return text.encode("utf-8")


def digest(value: Any) -> str:
    """SHA-256 of the canonical text, in hexadecimal."""
    return hashlib.sha256(canonical(value)).hexdigest()


def parse(data: bytes) -> Any:
    """The value in a JSON text, whatever its spacing and key order."""
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError as error:
        raise Refusal(Reason.NOT_UTF8, f"byte {error.start}") from None
    try:
        value = json.loads(
            text,
            object_pairs_hook=_object,
            parse_int=_integer,
            parse_float=_no_float,
            parse_constant=_no_float,
        )
        _check(value)
    except json.JSONDecodeError as error:
        raise Refusal(Reason.NOT_JSON, f"character {error.pos}") from None
    except RecursionError:
        raise Refusal(Reason.NOT_JSON, "nested too deeply") from None
    return value


def parse_canonical(data: bytes) -> Any:
    """The value in a JSON text that must be written in the one canonical way."""
    value = parse(data)
    if canonical(value) != data:
        raise Refusal(Reason.NOT_CANONICAL, "same value, written in another way")
    return value


def _check(value: Any) -> None:
    if value is None or isinstance(value, bool):
        return
    if isinstance(value, str):
        _check_text(value)
    elif isinstance(value, int):
        if abs(value) > MAX_INTEGER:
            raise Refusal(Reason.INTEGER_TOO_LARGE)
    elif isinstance(value, float):
        raise Refusal(Reason.FLOAT, str(value))
    elif isinstance(value, list):
        for item in value:
            _check(item)
    elif isinstance(value, dict):
        for key, item in value.items():
            if not isinstance(key, str) or not key.isascii():
                raise Refusal(Reason.KEY_NOT_ASCII, ascii(key))
            _check(item)
    else:
        raise Refusal(Reason.NOT_JSON, f"a {type(value).__name__}")


def _check_text(text: str) -> None:
    try:
        text.encode("utf-8")
    except UnicodeEncodeError as error:
        raise Refusal(Reason.NOT_UTF8, f"character {error.start}") from None


def _object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result = dict(pairs)
    if len(result) != len(pairs):
        raise Refusal(Reason.DUPLICATE_KEY)
    return result


def _integer(text: str) -> int:
    # Python itself refuses to read numbers of thousands of digits.
    if len(text) > len(str(-MAX_INTEGER)):
        raise Refusal(Reason.INTEGER_TOO_LARGE)
    return int(text)


def _no_float(text: str) -> NoReturn:
    raise Refusal(Reason.FLOAT, text)
