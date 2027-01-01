import json
import socket
import ssl
import threading
import time
from pathlib import Path
from typing import Any
from unittest import mock

from control_plane.evidence import names
from control_plane.evidence.errors import Reason, Refusal
from control_plane.evidence.ledger import CallStatus, Kind, Source
from control_plane.gateway import messages
from control_plane.gateway.gateway import Gateway, Provider as Target
from control_plane.gateway.key import read_key
from control_plane.wire.errors import DoorReason
from control_plane.wire.http import Limits
from control_plane.wire.listen import CONNECTION, MOST_AT_ONCE, Listener
from tests.gateway.provider import (
    BLOCK_START, EVENTS, MESSAGE, MODEL, START, STOP, USAGE, Provider, as_stream,
)
from tests.gateway.support import (
    HOME, LOOPBACK, DoorTest, Reply, post, read_reply, talk,
)
from tests.gateway.test_messages import (
    CUSTOM_TOOL, REQUEST, SEARCH_TOOL, SERVER_BLOCKS,
)

KEY = "throwaway-test-key-0123456789"
CELL_KEY = "key-from-the-cell"
VERSION = "2026-10-21"
TARGET = "/v1/messages"
HEADERS = {"content-type": "application/json", "anthropic-version": VERSION}
LIMITS = Limits(
    head_bytes=8192, body_bytes=100_000, answer_bytes=100_000, request_seconds=1, seconds=15
)
AFTER_THE_END = b"[more after the end]"
OTHER_SENDER = "127.0.0.2"
OTHER_CELL = "cell-2"


class GatewayTest(DoorTest):
    def setUp(self) -> None:
        super().setUp()
        self.provider = Provider()
        self.addCleanup(self.provider.close)
        key = self.folder / "provider-key"
        key.touch(0o600)
        key.write_text(KEY + "\n")
        self.gateway = Gateway(
            self.ledger, Target.on_this_machine(self.provider.port), read_key(key), LIMITS
        )
        self.door = self.listen()

    def listen(self, sender: str = HOME) -> Listener:
        door = Listener(
            HOME, 0, LOOPBACK, sender,
            lambda connection: self.gateway.serve(self.visitor, connection),
            self.turned_away(Source.GATEWAY),
        )
        self.addCleanup(door.close)
        return door

    def ask(self, request: dict[str, Any] = REQUEST, target: str = TARGET, **headers) -> Reply:
        lines = {**HEADERS, **{n.replace("_", "-"): v for n, v in headers.items()}}
        body = json.dumps(request).encode()
        return talk(self.door.port, post(target, body, lines, self.door.port))

    def call(self) -> dict[str, Any]:
        """The one model call in the ledger."""
        self.wait_for(lambda: self.bodies(Kind.MODEL_CALL))
        (body,) = self.bodies(Kind.MODEL_CALL)
        return body

    def everything_written(self) -> bytes:
        return b"".join(
            path.read_bytes() for path in self.place.rglob("*") if path.is_file()
        )


class HonestTest(GatewayTest):
    def test_whole_answer(self):
        reply = self.ask()
        self.assertEqual((200, MESSAGE), (reply.status, reply.json()))
        call = self.call()
        self.assertEqual((CallStatus.COMPLETE, USAGE), (call[names.STATUS], call[names.USAGE]))
        (entry,) = self.entries(Kind.MODEL_CALL)
        self.assertEqual(MODEL, entry[names.ATTRIBUTION][names.MODEL])
        self.assertEqual("task-1", entry[names.ATTRIBUTION][names.TASK])
        self.assertEqual([], self.tried)

    def test_stream(self):
        reply = self.ask({**REQUEST, "stream": True})
        events = [
            json.loads(line.removeprefix("data: "))
            for line in reply.body.decode().splitlines()
            if line.startswith("data: ")
        ]
        self.assertEqual(EVENTS, events)
        self.assertIn("text/event-stream", reply.headers)
        self.assertEqual(USAGE, self.call()[names.USAGE])

    def test_stream_arrives_as_it_is_made(self):
        first_seen = threading.Event()
        self.provider.between = lambda number: number == 1 and first_seen.wait(5)
        with socket.create_connection((HOME, self.door.port), timeout=5) as cell:
            body = json.dumps({**REQUEST, "stream": True}).encode()
            cell.sendall(post(TARGET, body, HEADERS, self.door.port))
            data = b""
            while b"message_start" not in data:
                data += cell.recv(65536)
            self.assertFalse(self.provider.sent_all.is_set())
            first_seen.set()
            read_rest(cell)

    def test_a_tool_in_the_cell_passes_unchanged(self):
        self.ask({**REQUEST, "tools": [CUSTOM_TOOL]})
        self.assertEqual([CUSTOM_TOOL], json.loads(self.provider.requests[0][2])["tools"])

    def test_error_of_the_provider_is_passed_on(self):
        error = {"type": "error", "error": {"type": "rate_limit_error", "message": "slow"}}
        self.provider.status = 429
        self.provider.parts = [json.dumps({**error, "request_id": "x"}).encode()]
        reply = self.ask()
        self.assertEqual((429, error), (reply.status, reply.json()))
        call = self.call()
        self.assertEqual(CallStatus.FAILED, call[names.STATUS])
        self.assertEqual(429, call[names.PROVIDER_STATUS])


class KeyTest(GatewayTest):
    def test_the_key_of_the_cell_is_replaced(self):
        self.ask(x_api_key=CELL_KEY, authorization=f"Bearer {CELL_KEY}")
        path, headers, _ = self.provider.requests[0]
        self.assertEqual((TARGET, KEY), (path, headers["x-api-key"]))
        self.assertNotIn("authorization", headers)
        self.assertNotIn(CELL_KEY, str(headers))

    def test_only_our_own_headers_reach_the_provider(self):
        self.ask(user_agent="agent with data", accept="data/data")
        headers = self.provider.requests[0][1]
        self.assertNotIn("data/data", headers.values())
        self.assertNotIn("agent with data", headers.values())

    def test_the_key_is_nowhere(self):
        self.ask()
        self.ask({**REQUEST, "stream": True})
        self.ask({"model": KEY})
        self.assertNotIn(KEY.encode(), self.everything_written())
        self.assertNotIn(KEY, repr(vars(self.gateway)))

    def test_an_answer_that_holds_the_key_is_ended(self):
        block = {"type": "text", "text": f"it is {KEY}"}
        self.provider.parts = [json.dumps({**MESSAGE, "content": [block]}).encode()]
        reply = self.ask()
        self.assertEqual(DoorReason.KEY_IN_ANSWER, reply.reason)
        self.assertNotIn(KEY.encode(), reply.body)
        self.provider.parts = [as_stream([START, {**BLOCK_START, "content_block": block}])]
        reply = self.ask({**REQUEST, "stream": True})
        self.assertIn(DoorReason.KEY_IN_ANSWER.encode(), reply.body)
        self.assertNotIn(KEY.encode(), reply.body)

    def test_an_error_that_holds_the_key_is_ended(self):
        self.provider.status = 401
        error = {"type": "authentication_error", "message": f"wrong key {KEY}"}
        self.provider.parts = [json.dumps({"type": "error", "error": error}).encode()]
        self.assertNotIn(KEY.encode(), self.ask().body)

    def test_refuses_a_key_file_that_is_not_safe(self):
        key = self.folder / "key"
        key.touch(0o600)
        for text in ("", "two words", "line\nline", "ü"):
            key.write_text(text)
            self.assert_refused(Reason.KEY_UNUSABLE, read_key, key)
        key.write_text(KEY)
        key.chmod(0o640)
        self.assert_refused(Reason.OPEN_TO_OTHERS, read_key, key)
        key.chmod(0o600)
        self.assert_refused(Reason.KEY_UNUSABLE, read_key, self.folder / "none")
        (self.folder / ".git").mkdir()
        self.assert_refused(Reason.INSIDE_REPOSITORY, read_key, key)

    def test_a_refusal_of_the_key_does_not_show_it(self):
        key = self.folder / "key"
        key.touch(0o600)
        key.write_text(KEY + " x")
        try:
            read_key(key)
        except Refusal as refusal:
            self.assertNotIn(KEY, str(refusal))


class RefusedTest(GatewayTest):
    def assert_reply(self, reason: DoorReason, reply: Reply) -> None:
        self.assertGreaterEqual(reply.status, 400)
        self.assertEqual(reason, reply.reason)
        self.assertEqual([], self.provider.requests)

    def raw(self, data: bytes) -> Reply:
        return talk(self.door.port, data)

    def test_used_as_a_proxy_or_for_another_path(self):
        for line, reason in (
            (f"GET {TARGET}", DoorReason.METHOD_NOT_ALLOWED),
            ("CONNECT factory-test.invalid:443", DoorReason.METHOD_NOT_ALLOWED),
            ("POST http://factory-test.invalid/v1/messages", DoorReason.PATH_NOT_ALLOWED),
            ("POST /v1/files", DoorReason.PATH_NOT_ALLOWED),
            (f"POST {TARGET}?x=1", DoorReason.PATH_NOT_ALLOWED),
            (f"POST {TARGET}/../files", DoorReason.PATH_NOT_ALLOWED),
            (f"POST /{TARGET}", DoorReason.PATH_NOT_ALLOWED),
        ):
            host = f"host: {HOME}:{self.door.port}"
            head = f"{line} HTTP/1.1\r\n{host}\r\ncontent-length: 0\r\n\r\n"
            self.assert_reply(reason, self.raw(head.encode()))
            self.assertEqual((Source.GATEWAY, reason, True),
                             (self.tried[-1].source, self.tried[-1].reason,
                              self.tried[-1].counted))

    def test_another_host(self):
        for host in ("factory-test.invalid", f"{HOME}:1", ""):
            self.assert_reply(DoorReason.HOST_NOT_ALLOWED, self.ask(host=host))

    def test_another_model_is_recorded_and_not_counted(self):
        self.assert_reply(
            DoorReason.MODEL_NOT_ALLOWED, self.ask({**REQUEST, "model": "other"})
        )
        call = self.call()
        self.assertEqual(
            (CallStatus.REFUSED, DoorReason.MODEL_NOT_ALLOWED),
            (call[names.STATUS], call[names.REASON]),
        )
        self.assertEqual([], self.tried)

    def test_unknown_header_or_version(self):
        self.assert_reply(DoorReason.HEADER_NOT_ALLOWED, self.ask(x_more="1"))
        self.assert_reply(DoorReason.HEADER_NOT_ALLOWED, self.ask(anthropic_beta="mcp"))
        self.assert_reply(DoorReason.HEADER_NOT_ALLOWED, self.ask(anthropic_version="1"))
        self.assert_reply(DoorReason.HEADER_NOT_ALLOWED, self.ask(content_type="text/plain"))

    def test_length_in_two_ways(self):
        head = f"POST {TARGET} HTTP/1.1\r\nhost: {HOME}:{self.door.port}\r\n"
        for lines, reason in (
            ("content-length: 2\r\ncontent-length: 2\r\n", DoorReason.HEADER_REPEATED),
            ("content-length: 2\r\nContent-Length: 3\r\n", DoorReason.HEADER_REPEATED),
            ("content-length: 2\r\ntransfer-encoding: chunked\r\n",
             DoorReason.LENGTH_UNCLEAR),
            ("transfer-encoding: chunked\r\n", DoorReason.LENGTH_UNCLEAR),
            ("content-length: +2\r\n", DoorReason.LENGTH_UNCLEAR),
            ("content-length: 2, 2\r\n", DoorReason.LENGTH_UNCLEAR),
            ("content-length: 1\r\n", DoorReason.LENGTH_UNCLEAR),
            ("", DoorReason.LENGTH_UNCLEAR),
        ):
            self.assert_reply(reason, self.raw((head + lines + "\r\n{}").encode()))

    def test_no_http(self):
        for data in (
            b"\r\n\r\n", b"hello\r\n\r\n", b"POST /v1/messages HTTP/1.0\r\n\r\n",
            b"POST /v1/messages HTTP/1.1\nhost: a\n\r\n\r\n",
            b"POST /v1/messages HTTP/1.1\r\nhost : a\r\n\r\n",
            b"POST /v1/messages HTTP/1.1\r\nhost: a\r\n more\r\n\r\n",
            b"POST /v1/messages HTTP/1.1\r\nhost: a\x00\r\n\r\n",
        ):
            self.assert_reply(DoorReason.NOT_HTTP, self.raw(data))

    def test_too_large(self):
        self.assert_reply(DoorReason.TOO_LARGE, self.ask(accept="x" * LIMITS.head_bytes))
        head = f"POST {TARGET} HTTP/1.1\r\nhost: {HOME}:{self.door.port}\r\n"
        large = f"content-length: {LIMITS.body_bytes + 1}\r\n\r\n"
        self.assert_reply(DoorReason.TOO_LARGE, self.raw((head + large).encode()))
        without_end = head + "x: " + "x" * 2 * LIMITS.head_bytes
        self.assert_reply(DoorReason.TOO_LARGE, self.raw(without_end.encode()))

    def test_never_ends_or_one_byte_at_a_time(self):
        whole = post(TARGET, json.dumps(REQUEST).encode(), HEADERS, self.door.port)
        start = time.monotonic()
        with socket.create_connection((HOME, self.door.port), timeout=5) as cell:
            cell.sendall(whole[:-1])
            self.assert_reply(DoorReason.TIME_LIMIT, read_reply(cell))
        with socket.create_connection((HOME, self.door.port), timeout=5) as cell:
            try:
                for byte in whole:
                    cell.sendall(bytes([byte]))
                    time.sleep(0.05)
            except OSError:
                pass
        self.assertLess(time.monotonic() - start, 4 * LIMITS.request_seconds)
        self.assertEqual([], self.provider.requests)

    def test_a_connection_without_a_word_is_no_try(self):
        socket.create_connection((HOME, self.door.port), timeout=5).close()
        self.ask({**REQUEST, "model": "other"})
        self.assertEqual([], self.tried)

    def test_another_sender(self):
        """The address of another cell, and nothing is read from it."""
        door = self.listen(sender=OTHER_SENDER)
        with socket.create_connection((HOME, door.port), timeout=5) as stranger:
            try:
                stranger.sendall(b"x")
                self.assertEqual(b"", stranger.recv(1))
            except OSError:
                pass
        self.wait_for(lambda: self.tried)
        self.assertEqual(
            [(Source.GATEWAY, f"{CONNECTION} from {HOME}", DoorReason.SENDER_NOT_ALLOWED,
              False)], self.tried,
        )

    def test_one_connection_too_many(self):
        """The door serves so many at once. The next one is turned away, and that is seen."""
        inside = [
            socket.create_connection((HOME, self.door.port), timeout=5)
            for _ in range(MOST_AT_ONCE)
        ]
        for cell in inside:
            self.addCleanup(cell.close)
        self.wait_for(lambda: self.gateway._running == MOST_AT_ONCE)
        with socket.create_connection((HOME, self.door.port), timeout=0.5) as one_more:
            self.assertEqual(b"", one_more.recv(1))
        self.wait_for(lambda: self.tried)
        self.assertEqual(
            [(Source.GATEWAY, CONNECTION, DoorReason.TOO_MUCH_AT_ONCE, False)], self.tried
        )
        inside[0].close()
        self.wait_for(lambda: self.gateway._running < MOST_AT_ONCE)
        self.assertEqual(200, self.ask().status)

    def test_a_request_that_is_broken_off_is_recorded(self):
        cell = socket.create_connection((HOME, self.door.port), timeout=5)
        cell.sendall(post(TARGET, b"{}", HEADERS, self.door.port)[:-1])
        self.wait_for(lambda: self.gateway._running)
        hang_up_at_once(cell)
        self.wait_for(lambda: self.tried)
        self.assertEqual((DoorReason.NOT_HTTP, False), self.tried[0][2:])

    def test_too_much_nesting_is_recorded(self):
        for levels in (300, 1500):
            content = '[{"type":"tool_result","tool_use_id":"t","content":' * levels
            said = '{"role":"user","content":' + content + '""' + "}]" * levels + "}"
            body = f'{{"model":"{MODEL}","max_tokens":9,"messages":[{said}]}}'.encode()
            with mock.patch("threading.excepthook"):
                reply = self.raw(post(TARGET, body, HEADERS, self.door.port))
            self.assert_reply(DoorReason.TOO_DEEP, reply)
        self.assertEqual(
            [(CallStatus.REFUSED, DoorReason.TOO_DEEP)] * 2,
            [(c[names.STATUS], c[names.REASON]) for c in self.bodies(Kind.MODEL_CALL)],
        )


class OwnMistakeTest(GatewayTest):
    """Something in our own code goes wrong. The call is recorded and answered anyway."""

    def assert_recorded(self, where: Any, name: str) -> None:
        broken = mock.Mock(side_effect=RuntimeError("a test"))
        with (
            mock.patch.object(where, name, broken),
            mock.patch("threading.excepthook") as reported,
        ):
            reply = self.ask()
            self.wait_for(lambda: reported.called)
        self.assertEqual(
            (500, DoorReason.CONTROL_PLANE_FAILED), (reply.status, reply.reason)
        )
        call = self.call()
        self.assertEqual(
            (CallStatus.FAILED, DoorReason.CONTROL_PLANE_FAILED),
            (call[names.STATUS], call[names.REASON]),
        )

    def test_while_the_request_is_checked(self):
        self.assert_recorded(messages, "check_request")

    def test_while_the_answer_is_checked(self):
        self.assert_recorded(messages, "check_answer")


class TogetherTest(GatewayTest):
    """What all calls in work of one cell may use, so that the others still get theirs."""

    def setUp(self) -> None:
        super().setUp()
        self.gateway._limits = LIMITS._replace(cell_bytes=LIMITS.body_bytes)
        other = self.visitor._replace(cell=OTHER_CELL)
        self.other_door = Listener(
            HOME, 0, LOOPBACK, HOME, lambda c: self.gateway.serve(other, c),
            self.turned_away(Source.GATEWAY),
        )
        self.addCleanup(self.other_door.close)

    def test_a_cell_that_uses_up_its_share(self):
        large = {**REQUEST, "system": "x" * (LIMITS.body_bytes * 2 // 3)}
        whole = post(TARGET, json.dumps(large).encode(), HEADERS, self.door.port)
        with socket.create_connection((HOME, self.door.port), timeout=5) as first:
            first.sendall(whole[:-1])
            time.sleep(0.2)
            reply = self.ask(large)
            self.assertEqual((429, DoorReason.TOO_MUCH_AT_ONCE), (reply.status, reply.reason))
            self.assertEqual("rate_limit_error", reply.json()["error"]["type"])
            at_other = post(TARGET, json.dumps(large).encode(), HEADERS, self.other_door.port)
            self.assertEqual(200, talk(self.other_door.port, at_other).status)
            first.sendall(whole[-1:])
            self.assertEqual(200, read_reply(first).status)
        self.assertEqual(200, self.ask(large).status)
        self.assertEqual([(DoorReason.TOO_MUCH_AT_ONCE, False)], [t[2:] for t in self.tried])


    def test_a_request_counts_until_its_answer_is_complete(self):
        large = {**REQUEST, "system": "x" * (LIMITS.body_bytes * 2 // 3)}
        halfway, go_on = threading.Event(), threading.Event()

        def between(number: int) -> None:
            if number == 1:
                halfway.set()
                go_on.wait(10)

        whole = json.dumps(MESSAGE).encode()
        self.provider.parts, self.provider.between = [whole[:9], whole[9:]], between
        first = threading.Thread(target=self.ask, args=(large,))
        first.start()
        self.assertTrue(halfway.wait(10))
        time.sleep(0.2)
        reply = self.ask(large)
        go_on.set()
        first.join()
        self.assertEqual(DoorReason.TOO_MUCH_AT_ONCE, reply.reason)

    def test_the_bodies_of_a_cell_are_read_one_at_a_time(self):
        """Values take far more memory than their text, and the share counts only the text."""
        check, inside, most = messages.check_request, [], []

        def slowly(*arguments: Any) -> messages.Checked:
            inside.append(1)
            most.append(len(inside))
            time.sleep(0.1)
            inside.pop()
            return check(*arguments)

        with mock.patch.object(messages, "check_request", slowly):
            senders = [threading.Thread(target=self.ask) for _ in range(4)]
            for sender in senders:
                sender.start()
            for sender in senders:
                sender.join()
        self.assertEqual([1] * 4, most)


class SlowProviderTest(GatewayTest):
    def test_the_time_limit_holds_for_the_whole_answer(self):
        """Each pause is shorter than the limit, and together they are longer."""
        seconds, pause = 2, 1.5
        self.gateway._limits = LIMITS._replace(seconds=seconds)
        self.provider.between = lambda number: time.sleep(pause)
        for stream in (False, True):
            self.provider.parts = [] if stream else [b"{", b"}", b" "]
            start = time.monotonic()
            self.ask({**REQUEST, "stream": stream})
            self.assertLess(time.monotonic() - start, seconds + pause / 2)
            call = self.bodies(Kind.MODEL_CALL)[-1]
            self.assertEqual(
                (CallStatus.FAILED, DoorReason.TIME_LIMIT),
                (call[names.STATUS], call[names.REASON]),
            )


class AnswerTest(GatewayTest):
    def test_a_tool_of_the_provider_is_not_sent_on(self):
        self.ask({**REQUEST, "tools": [SEARCH_TOOL]})
        self.assertNotIn(b"web_search", self.provider.requests[0][2])
        self.assertEqual([SEARCH_TOOL["type"]], self.call()[names.REMOVED_TOOLS])

    def test_an_answer_that_uses_one_is_ended(self):
        self.provider.parts = [
            json.dumps({**MESSAGE, "content": [SERVER_BLOCKS[0]]}).encode()
        ]
        reply = self.ask()
        self.assertEqual(DoorReason.PROVIDER_TOOL_USED, reply.reason)
        call = self.call()
        self.assertEqual((CallStatus.ENDED, USAGE), (call[names.STATUS], call[names.USAGE]))

    def test_a_stream_that_uses_one_is_ended_and_still_counted(self):
        bad = {**BLOCK_START, "content_block": SERVER_BLOCKS[0]}
        self.provider.parts = [as_stream([e]) for e in [START, bad, *EVENTS[1:]]]
        reply = self.ask({**REQUEST, "stream": True})
        self.assertIn(b"message_start", reply.body)
        self.assertNotIn(b"server_tool_use", reply.body)
        self.assertNotIn(b"message_stop", reply.body)
        self.assertIn(DoorReason.PROVIDER_TOOL_USED.encode(), reply.body)
        self.assertNotIn(AFTER_THE_END, reply.body)
        call = self.call()
        self.assertEqual((CallStatus.ENDED, USAGE), (call[names.STATUS], call[names.USAGE]))

    def test_the_cell_goes_away_in_the_middle(self):
        gone = threading.Event()
        self.provider.between = lambda number: number == 2 and gone.wait(5)
        cell = socket.create_connection((HOME, self.door.port), timeout=5)
        body = json.dumps({**REQUEST, "stream": True}).encode()
        cell.sendall(post(TARGET, body, HEADERS, self.door.port))
        cell.recv(1)
        hang_up_at_once(cell)
        gone.set()
        call = self.call()
        self.assertEqual((True, USAGE), (call[names.CELL_GONE], call[names.USAGE]))
        self.assertTrue(self.provider.sent_all.is_set())

    def test_answers_nobody_understands(self):
        long = json.dumps({**MESSAGE, "id": "x" * LIMITS.answer_bytes}).encode()
        for part, content_type, reason in (
            (b"not json", "", DoorReason.ANSWER_NOT_UNDERSTOOD),
            (json.dumps(MESSAGE).encode(), "text/html", DoorReason.ANSWER_NOT_UNDERSTOOD),
            (b"[]", "", DoorReason.ANSWER_NOT_UNDERSTOOD),
            (long, "", DoorReason.PROVIDER_FAILED),
        ):
            self.provider.parts, self.provider.content_type = [part], content_type
            reply = self.ask()
            self.assertEqual((502, reason), (reply.status, reply.reason))
        self.provider.content_type = ""
        self.provider.parts = [as_stream(EVENTS[:3])]
        self.assertNotIn(STOP["type"].encode(), self.ask({**REQUEST, "stream": True}).body)
        statuses = {call[names.STATUS] for call in self.bodies(Kind.MODEL_CALL)}
        self.assertEqual({CallStatus.FAILED}, statuses)

    def test_a_provider_that_sends_elsewhere(self):
        self.provider.status = 307
        error = {"type": "error", "error": {"type": "moved", "message": "elsewhere"}}
        self.provider.parts = [json.dumps(error).encode()]
        self.assertEqual(DoorReason.PROVIDER_FAILED, self.ask().reason)
        self.assertEqual(1, len(self.provider.requests))

    def test_no_provider(self):
        self.provider.close()
        self.assertEqual(502, self.ask().status)
        self.assertEqual(DoorReason.PROVIDER_FAILED, self.call()[names.REASON])


class ProviderTest(DoorTest):
    def test_plain_traffic_only_to_this_machine(self):
        self.assertEqual(HOME, Target.on_this_machine(1).host)
        self.assertTrue(Target("factory-test.invalid").encrypted)

    def test_the_certificate_and_its_name_are_checked(self):
        """Looks at the settings, because a real try needs a key and a certificate."""
        context = Target("factory-test.invalid").connect(1)._context
        self.assertEqual((ssl.CERT_REQUIRED, True), (context.verify_mode, context.check_hostname))


class BridgeTest(DoorTest):
    def test_a_door_hears_only_its_own_interface(self):
        """Tied to another one, it does not even hear its own address."""
        other = next(name for _, name in socket.if_nameindex() if name != LOOPBACK)
        door = Listener(
            HOME, 0, other, HOME, lambda connection: None, self.turned_away(Source.GATEWAY)
        )
        self.addCleanup(door.close)
        with self.assertRaises(OSError):
            socket.create_connection((HOME, door.port), timeout=0.5)


def hang_up_at_once(connection: socket.socket) -> None:
    """Without the usual goodbye."""
    connection.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, b"\1\0\0\0\0\0\0\0")
    connection.close()


def read_rest(connection: socket.socket) -> bytes:
    data = b""
    while part := connection.recv(65536):
        data += part
    return data
