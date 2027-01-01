"""The guard's packet filter, and the log of what it blocked.

Speaks to the kernel directly, so the image needs no extra program. Runs inside the cell.
The guard is there for the log. Nothing may depend on it for safety.
"""

import socket
import struct
import time
from collections.abc import Iterable, Iterator
from typing import NamedTuple

LOG_GROUP = 1
NAME_PORT = 53

_NETFILTER = 12
_NESTED = 0x8000
_REQUEST, _ACK, _CREATE, _APPEND = 1, 4, 0x400, 0x800
_ERROR = 2
_TABLES = 10 << 8
_LOG = 4 << 8
_BATCH_BEGIN, _BATCH_END = 16, 17
_NEW_TABLE, _NEW_CHAIN, _NEW_RULE = 0, 3, 6
_INET, _IPV4 = 1, socket.AF_INET

_TABLE = "factory"
_INPUT, _OUTPUT = 1, 3  # hooks
_DROP, _ACCEPT = 0, 1
_FILTER_ORDER, _REWRITE_ORDER = 0, -100

_REG_VERDICT, _REG_1, _REG_2 = 0, 1, 2
_KEY_IN, _KEY_OUT, _KEY_FAMILY, _KEY_PROTOCOL = 4, 5, 15, 16
_NETWORK, _TRANSPORT = 1, 2
_ESTABLISHED_OR_RELATED = 2 | 4
_LOOPBACK = 1
# The kernel of the cell sends these by itself: router and neighbour messages, reports.
_OWN_ICMP6 = (133, 134, 135, 136, 143)

_RECEIVE_BUFFER = 8 * 1024 * 1024
_SO_RCVBUFFORCE = 33
_COPY_BYTES = 128
_READ_SECONDS = 0.1


class Attempt(NamedTuple):
    protocol: str
    address: str
    port: int  # 0 when the protocol has none


def install(gateway: str, tcp_ports: Iterable[int], name_port: int) -> None:
    """Blocks everything but these ports of this address, and sends names there."""
    _lead_ipv6_here()
    host = socket.inet_aton(gateway)
    out, into, names = "out", "in", "names"
    messages = [
        _message(_NEW_TABLE, _INET, _text(1, _TABLE)),
        _chain(_INET, out, "filter", _OUTPUT, _FILTER_ORDER, _DROP),
        _chain(_INET, into, "filter", _INPUT, _FILTER_ORDER, _DROP),
        _rule(_INET, out, _meta(_KEY_OUT), _equal(_native(_LOOPBACK)), _verdict(_ACCEPT)),
        _rule(_INET, into, _meta(_KEY_IN), _equal(_native(_LOOPBACK)), _verdict(_ACCEPT)),
        _rule(_INET, into, _state(_ESTABLISHED_OR_RELATED), _verdict(_ACCEPT)),
    ]
    allowed = [(socket.IPPROTO_TCP, port) for port in (*tcp_ports, name_port)]
    for protocol, port in [*allowed, (socket.IPPROTO_UDP, name_port)]:
        messages.append(_rule(_INET, out, *_to(host, protocol, port), _verdict(_ACCEPT)))
    for kind in _OWN_ICMP6:
        is_kind = (
            _meta(_KEY_PROTOCOL), _equal(bytes([socket.IPPROTO_ICMPV6])),
            _load(_TRANSPORT, 0, 1), _equal(bytes([kind])),
        )
        messages.append(_rule(_INET, out, *is_kind, _verdict(_DROP)))
    is_tcp = _meta(_KEY_PROTOCOL), _equal(bytes([socket.IPPROTO_TCP]))
    messages.append(_rule(_INET, out, *is_tcp, _log(), _reject(reset=True)))
    messages.append(_rule(_INET, out, _log(), _reject(reset=False)))
    messages += [
        _message(_NEW_TABLE, _IPV4, _text(1, _TABLE)),
        _chain(_IPV4, names, "nat", _OUTPUT, _REWRITE_ORDER, _ACCEPT),
    ]
    for protocol in (socket.IPPROTO_UDP, socket.IPPROTO_TCP):
        send_on = _send_on(host, name_port)
        messages.append(_rule(_IPV4, names, *_to(host, protocol, NAME_PORT), *send_on))
    _send_batch(messages)


def _lead_ipv6_here() -> None:
    """A route to everywhere, so that a try gets as far as the filter and its log.

    Without one it fails before there is a packet. The route leads nowhere: the filter
    drops what takes it, and there is no router behind it.
    """
    new_route, route_family = 24, 0
    main_table, by_boot, everywhere, unicast = 254, 3, 0, 1
    way_out = 4
    header = struct.pack(
        "=BBBBBBBBI", socket.AF_INET6, 0, 0, 0, main_table, by_boot, everywhere, unicast, 0
    )
    body = header + _attribute(way_out, _native(socket.if_nametoindex("eth0")))
    message = struct.pack(
        "=IHHII", 16 + len(body), new_route, _REQUEST | _ACK | _CREATE, 0, 0
    ) + body
    with _open(route_family) as kernel:
        kernel.send(message)
        _check(kernel.recv(65536), "route")


class Log:
    """What the filter blocked, as it happens."""

    def __init__(self) -> None:
        self._socket = _open()
        self._socket.setsockopt(socket.SOL_SOCKET, _SO_RCVBUFFORCE, _RECEIVE_BUFFER)
        bind, copy_packet = 1, 2
        for attributes in (
            _attribute(1, bytes([bind])),
            _attribute(2, struct.pack(">IBx", _COPY_BYTES, copy_packet)),
            _attribute(4, struct.pack(">I", 1)),  # hold back for 10 ms at most
            _attribute(5, struct.pack(">I", 1)),
        ):
            message = _packet(_LOG | 1, _REQUEST | _ACK, 0, LOG_GROUP, attributes)
            self._socket.send(message)
            _check(self._socket.recv(65536), "log")
        self._socket.setblocking(False)

    def fileno(self) -> int:
        return self._socket.fileno()

    def read(self) -> tuple[list[Attempt], bool]:
        """New attempts, and whether some were lost because there were too many.

        Stops after a moment. In a flood it would never come to an end otherwise, and
        nobody would hear of the third attempt.
        """
        attempts, lost = [], False
        end = time.monotonic() + _READ_SECONDS
        while time.monotonic() < end:
            try:
                data = self._socket.recv(1024 * 1024)
            except BlockingIOError:
                return attempts, lost
            except OSError:  # the buffer was full
                lost = True
                continue
            for kind, content in _split(data):
                if kind == _LOG:
                    attempts += [
                        _read_packet(value)
                        for number, value in _attributes(content[4:])
                        if number == 9
                    ]
        return attempts, lost


def _read_packet(packet: bytes) -> Attempt:
    version = packet[0] >> 4 if packet else 0
    if version == 4 and len(packet) >= 20:
        protocol, start = packet[9], (packet[0] & 15) * 4
        address = socket.inet_ntop(socket.AF_INET, packet[16:20])
    elif version == 6 and len(packet) >= 40:
        protocol, start = packet[6], 40
        address = socket.inet_ntop(socket.AF_INET6, packet[24:40])
    else:
        return Attempt("unknown", "", 0)
    names = {1: "icmp", 6: "tcp", 17: "udp", 58: "icmp6"}
    ports = packet[start : start + 4]
    has_port = protocol in (6, 17) and len(ports) == 4
    port = struct.unpack(">H", ports[2:])[0] if has_port else 0
    return Attempt(names.get(protocol, f"protocol-{protocol}"), address, port)


# Rules, built from the kernel's small steps


def _to(host: bytes, protocol: int, port: int) -> tuple[bytes, ...]:
    return (
        _meta(_KEY_FAMILY), _equal(bytes([socket.AF_INET])),
        _load(_NETWORK, 16, 4), _equal(host),
        _meta(_KEY_PROTOCOL), _equal(bytes([protocol])),
        _load(_TRANSPORT, 2, 2), _equal(struct.pack(">H", port)),
    )


def _send_on(host: bytes, port: int) -> tuple[bytes, ...]:
    """Another destination for the packet."""
    destination = 1
    return (
        _step("immediate", _number(1, _REG_1), _value(2, host)),
        _step("immediate", _number(1, _REG_2), _value(2, struct.pack(">H", port))),
        _step("nat", _number(1, destination), _number(2, _IPV4), _number(3, _REG_1),
              _number(5, _REG_2)),
    )


def _meta(key: int) -> bytes:
    return _step("meta", _number(1, _REG_1), _number(2, key))


def _load(base: int, offset: int, length: int) -> bytes:
    return _step("payload", _number(1, _REG_1), _number(2, base), _number(3, offset),
                 _number(4, length))


def _equal(value: bytes) -> bytes:
    return _step("cmp", _number(1, _REG_1), _number(2, 0), _value(3, value))


def _state(bits: int) -> bytes:
    """Three steps: load the state of the connection, keep these bits, not zero."""
    state, not_equal = 0, 1
    return (
        _step("ct", _number(1, _REG_1), _number(2, state))
        + _step("bitwise", _number(1, _REG_1), _number(2, _REG_1), _number(3, 4),
                _value(4, _native(bits)), _value(5, _native(0)))
        + _step("cmp", _number(1, _REG_1), _number(2, not_equal), _value(3, _native(0)))
    )


def _verdict(code: int) -> bytes:
    verdict = _attribute(2 | _NESTED, _number(1, code))
    return _step("immediate", _number(1, _REG_VERDICT), _attribute(2 | _NESTED, verdict))


def _log() -> bytes:
    return _step("log", _attribute(1, struct.pack(">H", LOG_GROUP)),
                 _number(3, _COPY_BYTES), _attribute(4, struct.pack(">H", 1)))


def _reject(reset: bool) -> bytes:
    """An error at once, so that nobody waits, and one try leaves one line in the log."""
    by_reset, by_message, forbidden = 1, 2, 3
    kind = by_reset if reset else by_message
    return _step("reject", _number(1, kind), _attribute(2, bytes([forbidden])))


def _native(number: int) -> bytes:
    return struct.pack("=I", number)


def _value(number: int, data: bytes) -> bytes:
    return _attribute(number | _NESTED, _attribute(1, data))


def _step(name: str, *attributes: bytes) -> bytes:
    content = _text(1, name) + _attribute(2 | _NESTED, b"".join(attributes))
    return _attribute(1 | _NESTED, content)


def _rule(family: int, chain: str, *steps: bytes) -> bytes:
    content = _text(1, _TABLE) + _text(2, chain)
    content += _attribute(4 | _NESTED, b"".join(steps))
    return _message(_NEW_RULE, family, content, _APPEND)


def _chain(family: int, name: str, kind: str, hook: int, order: int, policy: int) -> bytes:
    place = _number(1, hook) + _attribute(2, struct.pack(">i", order))
    return _message(
        _NEW_CHAIN, family,
        _text(1, _TABLE) + _text(3, name) + _attribute(4 | _NESTED, place)
        + _number(5, policy) + _text(7, kind),
    )


# Messages to the kernel


def _message(kind: int, family: int, attributes: bytes, more: int = 0) -> bytes:
    flags = _REQUEST | _ACK | _CREATE | more
    return _packet(_TABLES | kind, flags, family, 0, attributes)


def _packet(kind: int, flags: int, family: int, resource: int, content: bytes) -> bytes:
    body = struct.pack(">BBH", family, 0, resource) + content
    return struct.pack("=IHHII", 16 + len(body), kind, flags, 0, 0) + body


def _attribute(number: int, data: bytes) -> bytes:
    size = 4 + len(data)
    return struct.pack("=HH", size, number) + data + bytes(-size % 4)


def _number(number: int, value: int) -> bytes:
    return _attribute(number, struct.pack(">I", value))


def _text(number: int, value: str) -> bytes:
    return _attribute(number, value.encode("ascii") + b"\0")


def _open(part: int = _NETFILTER) -> socket.socket:
    result = socket.socket(socket.AF_NETLINK, socket.SOCK_RAW, part)
    result.bind((0, 0))
    result.settimeout(5)
    return result


def _send_batch(messages: list[bytes]) -> None:
    begin = _packet(_BATCH_BEGIN, _REQUEST, 0, _TABLES >> 8, b"")
    end = _packet(_BATCH_END, _REQUEST, 0, _TABLES >> 8, b"")
    with _open() as kernel:
        kernel.send(begin + b"".join(messages) + end)
        answers = 0
        while answers < len(messages):
            answers += _check(kernel.recv(65536), "filter")


def _check(data: bytes, what: str) -> int:
    """Counts the good answers, and raises at the first bad one."""
    good = 0
    for kind, content in _split(data):
        if kind == _ERROR:
            code = struct.unpack("=i", content[:4])[0]
            if code:
                raise OSError(-code, f"the kernel refused the {what}")
            good += 1
    return good


def _split(data: bytes) -> Iterator[tuple[int, bytes]]:
    while len(data) >= 16:
        size, kind = struct.unpack("=IH", data[:6])
        yield kind, data[16:size]
        data = data[(size + 3) & ~3 :]


def _attributes(data: bytes) -> Iterator[tuple[int, bytes]]:
    while len(data) >= 4:
        size, number = struct.unpack("=HH", data[:4])
        if size < 4:
            return
        yield number & 0x3FFF, data[4:size]
        data = data[(size + 3) & ~3 :]
