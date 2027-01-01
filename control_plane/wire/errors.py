"""Why a door of the control plane turned a cell away. The codes never change meaning."""

from enum import StrEnum


class DoorReason(StrEnum):
    # How it was said
    NOT_HTTP = "not-http"
    TOO_LARGE = "too-large"
    TIME_LIMIT = "time-limit"
    HEADER_REPEATED = "header-repeated"
    HEADER_NOT_ALLOWED = "header-not-allowed"
    LENGTH_UNCLEAR = "length-unclear"
    TOO_DEEP = "too-deep"

    # Who came, and with how much at once
    SENDER_NOT_ALLOWED = "sender-not-allowed"
    TOO_MUCH_AT_ONCE = "too-much-at-once"

    # What the door is not for
    METHOD_NOT_ALLOWED = "method-not-allowed"
    PATH_NOT_ALLOWED = "path-not-allowed"
    HOST_NOT_ALLOWED = "host-not-allowed"

    # What was asked
    NOT_JSON = "not-json"
    FIELD_MISSING = "field-missing"
    FIELD_UNKNOWN = "field-unknown"
    FIELD_INVALID = "field-invalid"
    MODEL_NOT_ALLOWED = "model-not-allowed"
    SOURCE_NOT_ALLOWED = "source-not-allowed"

    # What the provider answered
    PROVIDER_FAILED = "provider-failed"
    PROVIDER_TOOL_USED = "provider-tool-used"
    ANSWER_NOT_UNDERSTOOD = "answer-not-understood"
    KEY_IN_ANSWER = "key-in-answer"

    # Our own mistake, whatever it was
    CONTROL_PLANE_FAILED = "control-plane-failed"


# A cell that asks for one of these tries to get somewhere else.
WAYS_OUT = frozenset(
    {
        DoorReason.METHOD_NOT_ALLOWED,
        DoorReason.PATH_NOT_ALLOWED,
        DoorReason.HOST_NOT_ALLOWED,
    }
)

_STATUS = {
    DoorReason.MODEL_NOT_ALLOWED: 403,
    DoorReason.PATH_NOT_ALLOWED: 404,
    DoorReason.METHOD_NOT_ALLOWED: 405,
    DoorReason.TIME_LIMIT: 408,
    DoorReason.TOO_LARGE: 413,
    DoorReason.HOST_NOT_ALLOWED: 421,
    DoorReason.TOO_MUCH_AT_ONCE: 429,
    DoorReason.CONTROL_PLANE_FAILED: 500,
    DoorReason.PROVIDER_FAILED: 502,
    DoorReason.PROVIDER_TOOL_USED: 502,
    DoorReason.ANSWER_NOT_UNDERSTOOD: 502,
    DoorReason.KEY_IN_ANSWER: 502,
}


class DoorRefusal(Exception):
    """The reason is fixed. The detail names a field, and never repeats a value."""

    def __init__(self, reason: DoorReason, detail: str = "") -> None:
        super().__init__(f"{reason}: {detail}" if detail else str(reason))
        self.reason = reason
        self.detail = detail

    @property
    def status(self) -> int:
        return _STATUS.get(self.reason, 400)
