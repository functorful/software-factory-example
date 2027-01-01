"""A small and strict part of HTTP/1.1: one request for each connection.

Everything that two programs could read in two ways is refused.
"""

import json
import re
import socket
import time
from collections.abc import Callable, Mapping
from typing import Any, NamedTuple

from control_plane.wire.errors import DoorReason, DoorRefusal

JSON = "application/json"
EVENT_STREAM = "text/event-stream"

_REQUEST_LINE = re.compile(rb"([A-Z]{1,16}) ([!-~]{1,2048}) HTTP/1\.1")
_HEADER_LINE = re.compile(rb"([A-Za-z0-9-]{1,64}):[ \t]*([ -~\t]*)")
_LENGTH = re.compile(r"[0-9]{1,10}")
_END_OF_HEAD = b"\r\n\r\n"
_LINGER_SECONDS = 1


class Limits(NamedTuple):
    head_bytes: int = 32 * 1024
    body_bytes: int = 16 * 1024 * 1024
    answer_bytes: int = 32 * 1024 * 1024
    cell_bytes: int = 64 * 1024 * 1024  # all calls in work of one cell together
    request_seconds: float = 30  # until the whole request is there
    seconds: float = 900  # for the whole exchange


class Head(NamedTuple):
    method: str
    target: str
    headers: Mapping[str, str]  # names in lower case
    rest: bytes  # what came after it


class NothingSaid(Exception):
    """Someone opened a connection and closed it. The probe of the control plane does."""


class Deadline:
    """One moment for everything, so that small steps cannot add up."""

    def __init__(self, seconds: float) -> None:
        self._end = time.monotonic() + seconds

    def left(self) -> float:
        left = self._end - time.monotonic()
        if left <= 0:
            raise DoorRefusal(DoorReason.TIME_LIMIT)
        return left


def read_head(connection: socket.socket, limits: Limits, deadline: Deadline) -> Head:
    data = b""
    while _END_OF_HEAD not in data:
        if len(data) >= limits.head_bytes:
            raise DoorRefusal(DoorReason.TOO_LARGE, "head")
        try:
            data += _receive(connection, limits.head_bytes, deadline)
        except _Ended:
            if not data:
                raise NothingSaid from None
            raise
    head, _, rest = data.partition(_END_OF_HEAD)
    if len(head) > limits.head_bytes:
        raise DoorRefusal(DoorReason.TOO_LARGE, "head")
    first, *lines = head.split(b"\r\n")
    request = _REQUEST_LINE.fullmatch(first)
    if not request:
        raise DoorRefusal(DoorReason.NOT_HTTP, "first line")
    headers: dict[str, str] = {}
    for line in lines:
        match = _HEADER_LINE.fullmatch(line)
        if not match:
            raise DoorRefusal(DoorReason.NOT_HTTP, "header")
        name = match[1].decode("ascii").lower()
        if name in headers:
            raise DoorRefusal(DoorReason.HEADER_REPEATED, name)
        headers[name] = match[2].decode("ascii").strip()
    return Head(request[1].decode("ascii"), request[2].decode("ascii"), headers, rest)


def read_body(
    connection: socket.socket,
    head: Head,
    limits: Limits,
    deadline: Deadline,
    hold: Callable[[int], None] = lambda size: None,
) -> bytes:
    """Exactly as many bytes as the one length says. `hold` hears it before they come."""
    length = head.headers.get("content-length", "")
    if "transfer-encoding" in head.headers or not _LENGTH.fullmatch(length):
        raise DoorRefusal(DoorReason.LENGTH_UNCLEAR)
    size = int(length)
    if size > limits.body_bytes:
        raise DoorRefusal(DoorReason.TOO_LARGE, "body")
    if len(head.rest) > size:
        raise DoorRefusal(DoorReason.LENGTH_UNCLEAR, "more than the length says")
    hold(size)
    parts, missing = [head.rest], size - len(head.rest)
    while missing:
        parts.append(_receive(connection, min(missing, 1024 * 1024), deadline))
        missing -= len(parts[-1])
    return b"".join(parts)


def send_json(connection: socket.socket, status: int, value: Any) -> None:
    body = json.dumps(value).encode("ascii")
    _send(connection, _head(status, JSON, f"content-length: {len(body)}") + body)


class Stream:
    """An answer that is sent while it is made. Without end() it is seen as cut."""

    def __init__(self, connection: socket.socket) -> None:
        self._connection = connection
        _send(connection, _head(200, EVENT_STREAM, "transfer-encoding: chunked"))

    def send(self, event: Mapping[str, Any]) -> None:
        text = f"event: {event['type']}\ndata: {json.dumps(event)}\n\n".encode("ascii")
        _send(self._connection, b"%x\r\n%s\r\n" % (len(text), text))

    def end(self) -> None:
        _send(self._connection, b"0\r\n\r\n")


def send_last(connection: socket.socket, status: int, value: Any) -> None:
    """An answer after a mistake of our own. Whoever asked may have gone already."""
    try:
        send_json(connection, status, value)
    except OSError:
        return
    finish(connection)


def finish(connection: socket.socket) -> None:
    """Closes so that the answer still arrives when not everything was read."""
    try:
        connection.shutdown(socket.SHUT_WR)
        end = time.monotonic() + _LINGER_SECONDS
        while (left := end - time.monotonic()) > 0:
            connection.settimeout(left)
            if not connection.recv(65536):
                return
    except OSError:
        pass  # it is gone already


class _Ended(DoorRefusal):
    def __init__(self) -> None:
        super().__init__(DoorReason.NOT_HTTP, "it ended too early")


def _receive(connection: socket.socket, most: int, deadline: Deadline) -> bytes:
    connection.settimeout(deadline.left())
    try:
        data = connection.recv(most)
    except TimeoutError:
        raise DoorRefusal(DoorReason.TIME_LIMIT) from None
    except OSError:
        raise _Ended from None  # it hung up without a goodbye
    if not data:
        raise _Ended
    return data


def _send(connection: socket.socket, data: bytes) -> None:
    """A cell that does not read is as good as gone."""
    connection.settimeout(10)
    connection.sendall(data)


def _head(status: int, content_type: str, length: str) -> bytes:
    lines = (
        f"HTTP/1.1 {status} {'OK' if status == 200 else 'Refused'}",
        f"content-type: {content_type}", length, "connection: close",
    )
    return "\r\n".join(lines).encode("ascii") + _END_OF_HEAD
