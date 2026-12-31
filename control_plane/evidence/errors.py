"""Why the evidence code refuses something. The reason codes never change meaning."""

from enum import StrEnum


class Reason(StrEnum):
    # Text and values
    NOT_JSON = "not-json"
    NOT_UTF8 = "not-utf8"
    NOT_CANONICAL = "not-canonical"
    DUPLICATE_KEY = "duplicate-key"
    KEY_NOT_ASCII = "key-not-ascii"
    FLOAT = "float"
    INTEGER_TOO_LARGE = "integer-too-large"

    # Keys and signatures
    KEY_UNUSABLE = "key-unusable"
    SIGNATURE_INVALID = "signature-invalid"
    ENVELOPE_INVALID = "envelope-invalid"


class Refusal(Exception):
    """Something was not accepted. The reason is fixed, the detail is for a person."""

    def __init__(self, reason: Reason, detail: str = "") -> None:
        super().__init__(f"{reason}: {detail}" if detail else str(reason))
        self.reason = reason
        self.detail = detail
