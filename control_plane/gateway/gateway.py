"""The model gateway: the only way from a cell to a model.

It checks a call, adds the key, sends it on, and checks the answer before the cell sees
it. It reads every answer to its end, also when the cell has gone or may not see the rest,
because the provider charges for it.
"""

import http.client
import io
import json
import socket
import ssl
import threading
from collections.abc import Iterator
from typing import Any, NamedTuple, Self

from control_plane.evidence import names
from control_plane.evidence.canonical import canonical
from control_plane.evidence.errors import Refusal
from control_plane.evidence.ledger import CallStatus, Kind, Ledger, Source
from control_plane.gateway import messages
from control_plane.gateway.key import ProviderKey
from control_plane.wire import http as wire
from control_plane.wire.errors import WAYS_OUT, DoorReason, DoorRefusal
from control_plane.wire.listen import Visitor
from control_plane.wire.room import Place, Room
from control_plane.wire.strict_json import load

_HTTPS = 443
_THIS_MACHINE = "127.0.0.1"
_VERSION = "anthropic-version"
_CONNECT_SECONDS = 30

# What an agent may send. Only the version is passed on, and only a known one.
_HEADERS = frozenset(
    {"host", "content-length", "content-type", "accept", "accept-encoding",
     "user-agent", "connection", "x-api-key", "authorization", _VERSION}
)
# The answer broke a rule. Everything else that goes wrong is a failure.
_BROKE_A_RULE = frozenset({DoorReason.PROVIDER_TOOL_USED, DoorReason.KEY_IN_ANSWER})
_NOT_UNDERSTOOD = frozenset(
    {DoorReason.NOT_JSON, DoorReason.TOO_DEEP, DoorReason.TOO_LARGE}
)


class Provider(NamedTuple):
    """Where calls go. The certificate is always checked."""

    host: str
    port: int = _HTTPS
    encrypted: bool = True

    @classmethod
    def on_this_machine(cls, port: int) -> Self:
        """A stand-in for tests. Plain traffic never leaves this machine."""
        return cls(_THIS_MACHINE, port, encrypted=False)

    def connect(self, seconds: float) -> http.client.HTTPConnection:
        if self.encrypted:
            context = ssl.create_default_context()
            return http.client.HTTPSConnection(
                self.host, self.port, timeout=seconds, context=context
            )
        return http.client.HTTPConnection(_THIS_MACHINE, self.port, timeout=seconds)


class _TimedSocket:
    """Gives the answer of the provider. No wait is longer than what is left of the call."""

    def __init__(self, connection: socket.socket, deadline: wire.Deadline) -> None:
        self._connection = connection
        self._deadline = deadline

    def makefile(self, mode: str) -> io.BufferedReader:
        return io.BufferedReader(_TimedAnswer(self._connection, self._deadline))


class _TimedAnswer(io.RawIOBase):
    def __init__(self, connection: socket.socket, deadline: wire.Deadline) -> None:
        self._connection = connection
        self._deadline = deadline
        self._answer = connection.makefile("rb", buffering=0)

    def readable(self) -> bool:
        return True

    def readinto(self, buffer: Any) -> int | None:
        self._connection.settimeout(self._deadline.left())
        try:
            return self._answer.readinto(buffer)
        except TimeoutError:
            raise DoorRefusal(DoorReason.TIME_LIMIT) from None

    def close(self) -> None:
        self._answer.close()
        super().close()


class _Call:
    """What the ledger will say about one call."""

    def __init__(self) -> None:
        self.recorded = False
        self.model = ""
        self.stream = False
        self.removed: tuple[str, ...] = ()
        self.usage: dict[str, Any] = {}
        self.provider_status = 0
        self.cell_gone = False


class Gateway:
    def __init__(
        self,
        ledger: Ledger,
        provider: Provider,
        key: ProviderKey,
        limits: wire.Limits = wire.Limits(),
    ) -> None:
        self._ledger = ledger
        self._provider = provider
        self._key = key
        self._limits = limits
        self._room = Room()
        self._running = 0
        self._changed = threading.Condition()

    def wait_until_idle(self, seconds: float) -> bool:
        """Whether every call has reached its end and the ledger."""
        with self._changed:
            return self._changed.wait_for(lambda: self._running == 0, seconds)

    def serve(self, visitor: Visitor, connection: socket.socket) -> None:
        """One call of this cell."""
        with self._changed:
            self._running += 1
        try:
            self._serve(visitor, connection)
        except wire.NothingSaid:
            return
        finally:
            with self._changed:
                self._running -= 1
                self._changed.notify_all()
        wire.finish(connection)

    def _serve(self, visitor: Visitor, connection: socket.socket) -> None:
        call = _Call()
        cell = _Cell(connection, call)
        deadline = wire.Deadline(self._limits.seconds)
        try:
            with self._room.enter(visitor.cell, self._limits.cell_bytes) as place:
                self._serve_in(place, visitor, connection, cell, call, deadline)
        except wire.NothingSaid:
            raise
        except Exception:
            # A mistake of our own. It must not be a way to make a call without a trace.
            failed = DoorRefusal(DoorReason.CONTROL_PLANE_FAILED)
            try:
                if not call.recorded:
                    self._record(visitor, call, CallStatus.FAILED, str(failed.reason))
            finally:
                cell.refuse(failed)
                wire.finish(connection)
            raise

    def _serve_in(
        self,
        place: Place,
        visitor: Visitor,
        connection: socket.socket,
        cell: "_Cell",
        call: _Call,
        deadline: wire.Deadline,
    ) -> None:
        try:
            body, version = self._read(visitor, connection, place)
        except DoorRefusal as refusal:
            call.recorded = True
            cell.refuse(refusal)
            return
        try:
            with place.alone(deadline):
                checked = messages.check_request(body, visitor.models)
            place.hold(len(checked.body))
        except DoorRefusal as refusal:
            self._record(visitor, call, CallStatus.REFUSED, str(refusal.reason))
            cell.refuse(refusal)
            return
        del body
        call.model, call.stream, call.removed = checked.model, checked.stream, checked.removed
        upstream = self._provider.connect(min(deadline.left(), _CONNECT_SECONDS))
        try:
            self._forward(visitor, cell, upstream, checked, version, call, deadline, place)
        finally:
            upstream.close()

    def _read(
        self, visitor: Visitor, connection: socket.socket, place: Place
    ) -> tuple[bytes, str]:
        """The body and the API version, if this door is meant for the request."""
        deadline = wire.Deadline(self._limits.request_seconds)
        target = "no request"
        try:
            head = wire.read_head(connection, self._limits, deadline)
            target = f"{head.method} {head.target[:200]}"
            self._check_head(head, connection)
            body = wire.read_body(connection, head, self._limits, deadline, place.hold)
            self._check_headers(head)
        except DoorRefusal as refusal:
            counted = refusal.reason in WAYS_OUT
            visitor.tried(Source.GATEWAY, target, str(refusal.reason), counted)
            raise
        return body, head.headers[_VERSION]

    def _check_head(self, head: wire.Head, connection: socket.socket) -> None:
        address, port = connection.getsockname()
        if head.method != "POST":
            raise DoorRefusal(DoorReason.METHOD_NOT_ALLOWED)
        if head.target != messages.PATH:
            raise DoorRefusal(DoorReason.PATH_NOT_ALLOWED)
        if head.headers.get("host") != f"{address}:{port}":
            raise DoorRefusal(DoorReason.HOST_NOT_ALLOWED)

    def _check_headers(self, head: wire.Head) -> None:
        for name in head.headers:
            if name not in _HEADERS:
                raise DoorRefusal(DoorReason.HEADER_NOT_ALLOWED, name)
        if head.headers.get("content-type") != wire.JSON:
            raise DoorRefusal(DoorReason.HEADER_NOT_ALLOWED, "content-type")
        if head.headers.get(_VERSION) not in messages.VERSIONS:
            raise DoorRefusal(DoorReason.HEADER_NOT_ALLOWED, _VERSION)

    def _forward(
        self,
        visitor: Visitor,
        cell: "_Cell",
        upstream: http.client.HTTPConnection,
        checked: messages.Checked,
        version: str,
        call: _Call,
        deadline: wire.Deadline,
        place: Place,
    ) -> None:
        try:
            response = self._send(upstream, checked.body, version, call, deadline)
            if call.provider_status != 200:
                answer = messages.clean_error(load(self._read_all(response, place)))
                self._refuse_key(answer)
                reason = f"status-{call.provider_status}"
                self._record(visitor, call, CallStatus.FAILED, reason)
                cell.send_json(call.provider_status, answer)
                return
            if call.stream:
                self._pass_stream(cell, response, call)
            else:
                answer = load(self._read_all(response, place))
                messages.add_usage(call.usage, answer if isinstance(answer, dict) else {})
                messages.check_answer(answer)
                self._refuse_key(answer)
        except DoorRefusal as refusal:
            if refusal.reason in _NOT_UNDERSTOOD:
                refusal = DoorRefusal(DoorReason.ANSWER_NOT_UNDERSTOOD)
            broke = refusal.reason in _BROKE_A_RULE
            status = CallStatus.ENDED if broke else CallStatus.FAILED
            self._record(visitor, call, status, str(refusal.reason))
            cell.refuse(refusal)
            return
        self._record(visitor, call, CallStatus.COMPLETE)
        if call.stream:
            cell.end()
        else:
            cell.send_json(200, answer)

    def _send(
        self,
        upstream: http.client.HTTPConnection,
        body: bytes,
        version: str,
        call: _Call,
        deadline: wire.Deadline,
    ) -> http.client.HTTPResponse:
        headers = {
            "content-type": wire.JSON,
            "accept": wire.EVENT_STREAM if call.stream else wire.JSON,
            "accept-encoding": "identity",
            _VERSION: version,
            "x-api-key": self._key.reveal(),
        }
        upstream.response_class = lambda connection, *more, **named: (
            http.client.HTTPResponse(_TimedSocket(connection, deadline), *more, **named)
        )
        try:
            upstream.connect()
            upstream.sock.settimeout(deadline.left())
            upstream.request("POST", messages.PATH, body, headers)
            response = upstream.getresponse()
        except (OSError, http.client.HTTPException):
            raise DoorRefusal(DoorReason.PROVIDER_FAILED) from None
        call.provider_status = response.status
        if 300 <= response.status < 400:
            raise DoorRefusal(DoorReason.PROVIDER_FAILED, "it sends elsewhere")
        streams = call.stream and response.status == 200
        expected = wire.EVENT_STREAM if streams else wire.JSON
        if response.headers.get_content_type() != expected:
            raise DoorRefusal(DoorReason.ANSWER_NOT_UNDERSTOOD, "content-type")
        return response

    def _pass_stream(
        self,
        cell: "_Cell",
        response: http.client.HTTPResponse,
        call: _Call,
    ) -> None:
        """Sends each event on once it is checked. After a bad one, it only reads."""
        problems: list[DoorRefusal] = []
        last = ""
        for event in _events(self._read_parts(response)):
            messages.add_usage(call.usage, event)
            last = event.get("type")
            if problems:
                continue
            try:
                messages.check_event(event)
                self._refuse_key(event)
            except DoorRefusal as refusal:
                problems.append(refusal)
                cell.refuse_stream(refusal)
                continue
            cell.send_event(event)
        if problems:
            raise problems[0]
        if last != messages.STOP_EVENT:
            raise DoorRefusal(DoorReason.PROVIDER_FAILED, "the answer was cut")

    def _read_all(self, response: http.client.HTTPResponse, place: Place) -> bytes:
        """Counts on top of the request, which stays until the call ends."""
        parts = []
        for part in self._read_parts(response):
            parts.append(part)
            place.hold_more(len(part))
        return b"".join(parts)

    def _read_parts(self, response: http.client.HTTPResponse) -> Iterator[bytes]:
        size = 0
        while True:
            try:
                part = response.read1(65536)
            except (OSError, http.client.HTTPException):
                raise DoorRefusal(DoorReason.PROVIDER_FAILED, "while it answered") from None
            if not part:
                return
            size += len(part)
            if size > self._limits.answer_bytes:
                raise DoorRefusal(DoorReason.PROVIDER_FAILED, "the answer is too large")
            yield part

    def _refuse_key(self, value: Any) -> None:
        if self._key.is_in(json.dumps(value, ensure_ascii=False).encode("utf-8", "replace")):
            raise DoorRefusal(DoorReason.KEY_IN_ANSWER)

    def _record(
        self, visitor: Visitor, call: _Call, status: CallStatus, reason: str = ""
    ) -> None:
        body: dict[str, Any] = {
            names.STATUS: str(status),
            names.STREAM: call.stream,
            names.CELL_GONE: call.cell_gone,
            names.USAGE: _as_written(call.usage),
        }
        if reason:
            body[names.REASON] = reason
        if call.removed:
            body[names.REMOVED_TOOLS] = list(call.removed)
        if call.provider_status:
            body[names.PROVIDER_STATUS] = call.provider_status
        model = {names.MODEL: call.model} if call.model else {}
        self._ledger.append(Kind.MODEL_CALL, body, {**visitor.attribution, **model})
        call.recorded = True


class _Cell:
    """The side of the cell. Once it has gone, everything sent to it is dropped."""

    def __init__(self, connection: socket.socket, call: _Call) -> None:
        self._connection = connection
        self._call = call
        self._stream: list[wire.Stream] = []

    def send_event(self, event: dict[str, Any]) -> None:
        self._try(lambda: self._opened().send(event))

    def send_json(self, status: int, value: Any) -> None:
        self._try(lambda: wire.send_json(self._connection, status, value))

    def end(self) -> None:
        self._try(lambda: self._opened().end())

    def refuse_stream(self, refusal: DoorRefusal) -> None:
        """An error event, and then the end."""
        self.send_event(messages.error(refusal))
        self.end()

    def refuse(self, refusal: DoorRefusal) -> None:
        """Nothing more if a stream was refused already, or cut for all to see."""
        if not self._stream:
            self.send_json(refusal.status, messages.error(refusal))

    def _opened(self) -> wire.Stream:
        if not self._stream:
            self._stream.append(wire.Stream(self._connection))
        return self._stream[0]

    def _try(self, send) -> None:
        if self._call.cell_gone:
            return
        try:
            send()
        except OSError:
            self._call.cell_gone = True


def _events(parts: Iterator[bytes]) -> Iterator[dict[str, Any]]:
    """The events in a stream. The name of an event is also in its data."""
    data, lines = b"", []
    for part in parts:
        *complete, data = (data + part).split(b"\n")
        for line in complete:
            line = line.removesuffix(b"\r")
            if line.startswith(b"data:"):
                lines.append(line.removeprefix(b"data:"))
            elif not line and lines:
                event = load(b"\n".join(lines))
                if not isinstance(event, dict):
                    raise DoorRefusal(DoorReason.ANSWER_NOT_UNDERSTOOD, "event")
                yield event
                lines = []


def _as_written(usage: dict[str, Any]) -> dict[str, Any]:
    """The provider's figures. The ledger takes no fractions, so those go in as text."""
    try:
        canonical(usage)
    except Refusal:
        return {"text": json.dumps(usage)[:4000]}
    return usage
