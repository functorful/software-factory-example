"""The resource broker: a cell asks for a thing by kind and name, and never by address.

Until packages come (step 2.9) it serves one kind, texts from a small fixed catalogue.
Every other kind is refused with its code.
"""

import hashlib
import re
import socket
import threading
from collections.abc import Mapping
from enum import StrEnum
from pathlib import Path
from typing import Any, NamedTuple, NoReturn, Self

from control_plane.evidence import names
from control_plane.evidence.canonical import canonical
from control_plane.evidence.errors import Refusal
from control_plane.evidence.ledger import Kind, Ledger, RequestStatus, Source
from control_plane.wire import http as wire
from control_plane.wire.errors import WAYS_OUT, DoorReason, DoorRefusal
from control_plane.wire.listen import Visitor
from control_plane.wire.strict_json import load

REQUEST_PATH = "/v1/requests"
CONTENT_PATH = "/v1/content/"
TEST_TEXT = "test-text"

_CATALOGUE = Path(__file__).parent / "catalogue"
_LIST = "catalogue.json"
_MOST_PURPOSE = 300
_PLAIN = "text/plain"
_KIND = re.compile(r"[a-z][a-z0-9-]{0,40}")
_NOT_A_KIND = "not-a-kind"

# The fields that chapter 6 asks of every request, and the name for our one kind.
_FIELDS: dict[str, type] = {
    "kind": str, "name": str, "task": str, "cell": str, "content_type": str,
    "max_bytes": int, "max_tokens": int, "purpose": str,
}


class BrokerReason(StrEnum):
    """The codes of the blueprint's chapter 6. Agents stop asking when they see one."""

    NOT_IN_CATALOG = "not-in-catalog"
    COOLDOWN_ACTIVE = "cooldown-active"  # not used before packages come
    BUDGET_EXCEEDED = "budget-exceeded"
    SCAN_FAILED = "scan-failed"  # not used before there is a scan
    KIND_NOT_ALLOWED = "kind-not-allowed"


class Text(NamedTuple):
    text: str
    sha256: str
    size: int


class Catalogue(NamedTuple):
    texts: Mapping[str, Text]

    @classmethod
    def read(cls, folder: Path = _CATALOGUE) -> Self:
        """All texts, each only if it is the one that was listed."""
        texts = {}
        for name, item in load((folder / _LIST).read_bytes()).items():
            data = (folder / item["file"]).read_bytes()
            if hashlib.sha256(data).hexdigest() != item["sha256"]:
                raise DoorRefusal(DoorReason.FIELD_INVALID, f"{name} has changed")
            texts[name] = Text(data.decode("utf-8"), item["sha256"], len(data))
        return cls(texts)


class Broker:
    def __init__(
        self,
        ledger: Ledger,
        catalogue: Catalogue,
        most_requests: int = 100,
        limits: wire.Limits = wire.Limits(body_bytes=64 * 1024),
    ) -> None:
        self.ledger = ledger
        self.catalogue = catalogue
        self.most_requests = most_requests
        self.limits = limits

    def session(self, visitor: Visitor) -> "Session":
        return Session(self, visitor)


class Session:
    """What one cell has asked for, and may read."""

    def __init__(self, broker: Broker, visitor: Visitor) -> None:
        self._broker = broker
        self._visitor = visitor
        self._handles: dict[str, Text] = {}
        self._asked = 0
        self._lock = threading.Lock()

    def serve(self, connection: socket.socket) -> None:
        """One request of this cell."""
        try:
            status, answer = self._answer(connection)
        except wire.NothingSaid:
            return
        except Exception:
            # For example a ledger that takes no entry. Then nothing is served either.
            failed = DoorRefusal(DoorReason.CONTROL_PLANE_FAILED)
            wire.send_last(connection, failed.status, _refused(failed.reason))
            raise
        wire.send_json(connection, status, answer)
        wire.finish(connection)

    def _answer(self, connection: socket.socket) -> tuple[int, dict[str, Any]]:
        limits = self._broker.limits
        deadline = wire.Deadline(limits.request_seconds)
        target = "no request"
        try:
            head = wire.read_head(connection, limits, deadline)
            target = f"{head.method} {head.target[:200]}"
            address, port = connection.getsockname()
            if head.headers.get("host") != f"{address}:{port}":
                raise DoorRefusal(DoorReason.HOST_NOT_ALLOWED)
            if head.method == "GET" and head.target.startswith(CONTENT_PATH):
                return self._content(target, head.target.removeprefix(CONTENT_PATH))
            if head.target != REQUEST_PATH:
                raise DoorRefusal(DoorReason.PATH_NOT_ALLOWED)
            if head.method != "POST":
                raise DoorRefusal(DoorReason.METHOD_NOT_ALLOWED)
            body = wire.read_body(connection, head, limits, deadline)
        except DoorRefusal as refusal:
            counted = refusal.reason in WAYS_OUT
            self._visitor.tried(Source.BROKER, target, str(refusal.reason), counted)
            return refusal.status, _refused(refusal.reason)
        return self._decide(body)

    def _content(self, target: str, handle: str) -> tuple[int, dict[str, Any]]:
        with self._lock:
            text = self._handles.get(handle)
        if text:
            return 200, {"content": text.text, "label": _label(text)}
        self._visitor.tried(Source.BROKER, target, BrokerReason.NOT_IN_CATALOG, False)
        return 404, _refused(BrokerReason.NOT_IN_CATALOG)

    def _check(self, request: Any) -> dict[str, Any]:
        """Exactly the known fields, from the cell and for the task that we know."""
        if not isinstance(request, dict):
            raise DoorRefusal(DoorReason.FIELD_INVALID)
        for name in request:
            if name not in _FIELDS:
                raise DoorRefusal(DoorReason.FIELD_UNKNOWN, ascii(name)[:80])
        for name, kind in _FIELDS.items():
            if name not in request:
                raise DoorRefusal(DoorReason.FIELD_MISSING, name)
            if type(request[name]) is not kind or not _can_be_stored(request[name]):
                raise DoorRefusal(DoorReason.FIELD_INVALID, name)
        known = {
            "task": self._visitor.attribution.get(names.TASK, ""),
            "cell": self._visitor.cell,
            "content_type": _PLAIN,
        }
        good = {name: request[name] == value for name, value in known.items()}
        good |= {name: request[name] >= 0 for name in ("max_bytes", "max_tokens")}
        good["purpose"] = len(request["purpose"]) <= _MOST_PURPOSE
        for name, is_good in good.items():
            if not is_good:
                raise DoorRefusal(DoorReason.FIELD_INVALID, name)
        return request

    def _decide(self, body: bytes) -> tuple[int, dict[str, Any]]:
        """Every request counts towards the limit, whatever is in it."""
        with self._lock:
            self._asked += 1
            over = self._asked - self._broker.most_requests
        if over > 1:  # the ledger has this already
            return 200, _refused(BrokerReason.BUDGET_EXCEEDED)
        try:
            request = self._check(load(body))
        except DoorRefusal as refusal:
            if over > 0:
                return 200, self._refuse({}, BrokerReason.BUDGET_EXCEEDED)
            return refusal.status, self._refuse({}, refusal.reason, refusal.detail)
        if over > 0:
            return 200, self._refuse(request, BrokerReason.BUDGET_EXCEEDED)
        return 200, self._look_up(request)

    def _look_up(self, request: dict[str, Any]) -> dict[str, Any]:
        text = self._broker.catalogue.texts.get(request["name"])
        if request["kind"] != TEST_TEXT:
            return self._refuse(request, BrokerReason.KIND_NOT_ALLOWED)
        if not text:
            return self._refuse(request, BrokerReason.NOT_IN_CATALOG)
        # A token is never shorter than a byte, so the bytes are a safe upper bound.
        if text.size > min(request["max_bytes"], request["max_tokens"]):
            return self._refuse(request, BrokerReason.BUDGET_EXCEEDED)
        self._record(request, "", "", text)
        with self._lock:  # only now, so that nothing is read that the ledger does not have
            self._handles[text.sha256] = text
        return {"status": "served", "handle": text.sha256, "label": _label(text)}

    def _refuse(
        self, request: dict[str, Any], reason: BrokerReason | DoorReason, detail: str = ""
    ) -> dict[str, Any]:
        self._record(request, str(reason), detail)
        return _refused(reason)

    def _record(
        self, request: dict[str, Any], reason: str, detail: str, *served: Text
    ) -> None:
        """A request that is not well formed comes as {}: nothing in it can be relied on."""
        status = RequestStatus.SERVED if served else RequestStatus.REFUSED
        kind = request.get("kind", "")
        body: dict[str, Any] = {
            names.STATUS: str(status),
            names.REQUEST_KIND: kind if _KIND.fullmatch(kind) else _NOT_A_KIND,
        }
        free_text = {
            names.NAME: request.get("name", "")[:200],
            names.PURPOSE: request.get("purpose", ""),
            names.REASON: reason,
            names.DETAIL: detail,
        }
        body |= {name: value for name, value in free_text.items() if value.strip()}
        for text in served:
            body |= {names.SHA256: text.sha256, names.BYTES: text.size}
        self._broker.ledger.append(
            Kind.RESOURCE_REQUEST, body, self._visitor.attribution
        )


def _can_be_stored(value: str | int) -> bool:
    """The ledger refuses half a character and very large numbers."""
    try:
        canonical(value)
    except Refusal:
        return False
    return True


def _label(text: Text) -> dict[str, Any]:
    return {
        "source": "factory-catalogue", "sha256": text.sha256, "bytes": text.size,
        "trust_grade": "written-by-the-factory", "verdicts": [],
    }


def _refused(reason: str) -> dict[str, Any]:
    return {"status": "refused", "reason": str(reason)}
