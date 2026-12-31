"""The provider key. It is read from a file of the operator and goes to the provider only."""

import re
import stat
from pathlib import Path

from control_plane.evidence.errors import Reason, Refusal
from control_plane.evidence.ledger import refuse_repository

_KEY = re.compile(r"([!-~]{8,512})\n?")
_OTHERS = 0o077


class ProviderKey:
    """Holds the key so that printing it by accident shows nothing."""

    def __init__(self, text: str) -> None:
        self._text = text

    def reveal(self) -> str:
        return self._text

    def is_in(self, data: bytes) -> bool:
        return self._text.encode("ascii") in data

    def __repr__(self) -> str:
        return "ProviderKey(hidden)"


def read_key(path: Path) -> ProviderKey:
    """Only from a file that nobody else can read, outside every git repository."""
    path = path.resolve()
    refuse_repository(path.parent)
    try:
        mode = stat.S_IMODE(path.stat().st_mode)
        text = path.read_text("ascii")
    except (OSError, UnicodeDecodeError):
        raise Refusal(Reason.KEY_UNUSABLE, "cannot read the provider key") from None
    if mode & _OTHERS:
        raise Refusal(Reason.OPEN_TO_OTHERS, "the provider key")
    match = _KEY.fullmatch(text)
    if not match:
        raise Refusal(Reason.KEY_UNUSABLE, "expected one line without spaces")
    return ProviderKey(match[1])
