import json
from typing import Any
from unittest import mock

from control_plane.broker.broker import (
    CONTENT_PATH, REQUEST_PATH, TEST_TEXT, Broker, BrokerReason, Catalogue,
)
from control_plane.evidence import names
from control_plane.evidence.canonical import digest
from control_plane.evidence.errors import Reason, Refusal
from control_plane.evidence.ledger import Kind, RequestStatus, Source
from control_plane.wire.errors import DoorReason, DoorRefusal
from control_plane.wire.http import Limits
from control_plane.wire.listen import Listener
from tests.gateway.support import CELL, HOME, LOOPBACK, TASK, DoorTest, Reply, post, talk

TEXT = "greeting"
REQUEST = {
    "kind": TEST_TEXT, "name": TEXT, "task": TASK, "cell": CELL,
    "content_type": "text/plain", "max_bytes": 10_000, "max_tokens": 1000,
    "purpose": "to say hello",
}
OTHER_KINDS = [
    "package", "versioned-docs", "catalog-url", "registered-api", "source-archive",
    "web-search", "open-web-url", "tool-or-image", "made-up",
]
MOST = 5
OTHER_CELL = "cell-other"
HALF_A_CHARACTER = chr(0xD800)
NO_LIMIT = 1000
NOT_WELL_FORMED = [
    (DoorReason.FIELD_UNKNOWN, {"more": 1}),
    (DoorReason.FIELD_UNKNOWN, {HALF_A_CHARACTER: 1}),
    (DoorReason.FIELD_MISSING, {"purpose": "leave out"}),
    (DoorReason.FIELD_INVALID, {"task": "other"}),
    (DoorReason.FIELD_INVALID, {"cell": OTHER_CELL}),
    (DoorReason.FIELD_INVALID, {"max_bytes": "1"}),
    (DoorReason.FIELD_INVALID, {"max_bytes": -1}),
    (DoorReason.FIELD_INVALID, {"max_bytes": True}),
    (DoorReason.FIELD_INVALID, {"max_tokens": 2**60}),
    (DoorReason.FIELD_INVALID, {"kind": 1}),
    (DoorReason.FIELD_INVALID, {"name": ["a"]}),
    (DoorReason.FIELD_INVALID, {"purpose": "x" * 301}),
    (DoorReason.FIELD_INVALID, {"content_type": "text/html"}),
]
LIMITS = Limits(head_bytes=4096, body_bytes=4096, request_seconds=1)


class BrokerTest(DoorTest):
    def setUp(self) -> None:
        super().setUp()
        self.catalogue = Catalogue.read()
        self.open_door(MOST)

    def open_door(self, most: int) -> None:
        self.broker = Broker(self.ledger, self.catalogue, most_requests=most, limits=LIMITS)
        session = self.broker.session(self.visitor)
        self.door = Listener(
            HOME, 0, LOOPBACK, HOME, session.serve, self.turned_away(Source.BROKER)
        )
        self.addCleanup(self.door.close)

    def ask(self, target: str = REQUEST_PATH, **changes: Any) -> Reply:
        request = {k: v for k, v in {**REQUEST, **changes}.items() if v != "leave out"}
        return self.send(json.dumps(request).encode(), target)

    def send(self, body: bytes, target: str = REQUEST_PATH, **headers: str) -> Reply:
        headers = {"content-type": "application/json", **headers}
        return talk(self.door.port, post(target, body, headers, self.door.port))

    def fetch(self, handle: str) -> Reply:
        host = f"host: {HOME}:{self.door.port}"
        head = f"GET {CONTENT_PATH}{handle} HTTP/1.1\r\n{host}\r\n\r\n"
        return talk(self.door.port, head.encode())

    def assert_answer(self, reason: str, reply: Reply) -> None:
        self.assertEqual({"status": "refused", "reason": reason}, reply.json())

    def test_a_text_from_the_catalogue(self):
        answer = self.ask().json()
        content = self.catalogue.texts[TEXT]
        self.assertEqual("served", answer["status"])
        label = answer["label"]
        self.assertEqual("factory-catalogue", label["source"])
        self.assertEqual(content.sha256, label["sha256"])
        self.assertEqual({"source", "sha256", "bytes", "trust_grade", "verdicts"}, set(label))
        reply = self.fetch(answer["handle"])
        self.assertEqual({"content": content.text, "label": label}, reply.json())
        (body,) = self.bodies(Kind.RESOURCE_REQUEST)
        self.assertEqual(
            (RequestStatus.SERVED, TEXT, content.sha256, REQUEST["purpose"]),
            (body[names.STATUS], body[names.NAME], body[names.SHA256], body[names.PURPOSE]),
        )
        self.assertEqual([], self.tried)

    def test_every_other_kind_is_refused(self):
        for kind in OTHER_KINDS[:MOST]:
            self.assert_answer(BrokerReason.KIND_NOT_ALLOWED, self.ask(kind=kind))
        self.assertEqual(
            {RequestStatus.REFUSED},
            {b[names.STATUS] for b in self.bodies(Kind.RESOURCE_REQUEST)},
        )
        self.assertEqual([], self.tried)

    def test_not_in_the_catalogue(self):
        for name in ("other", "../greeting", "", "catalogue.json"):
            self.assert_answer(BrokerReason.NOT_IN_CATALOG, self.ask(name=name))

    def test_larger_than_the_request_allows(self):
        self.assert_answer(BrokerReason.BUDGET_EXCEEDED, self.ask(max_bytes=1))
        self.assert_answer(BrokerReason.BUDGET_EXCEEDED, self.ask(max_tokens=1))

    def test_the_same_thing_without_end(self):
        for _ in range(MOST):
            self.assertEqual("served", self.ask().json()["status"])
        for _ in range(3):
            self.assert_answer(BrokerReason.BUDGET_EXCEEDED, self.ask())
        # The ledger does not grow with a cell that will not stop.
        self.assertEqual(MOST + 1, len(self.bodies(Kind.RESOURCE_REQUEST)))

    def test_requests_that_are_not_well_formed(self):
        """Each leaves an entry with its reason, and none counts as an attempt."""
        self.open_door(NO_LIMIT)
        for reason, changes in NOT_WELL_FORMED:
            reply = self.ask(**changes)
            self.assertEqual(400, reply.status, changes)
            self.assert_answer(reason, reply)
        self.assert_answer(DoorReason.NOT_JSON, self.send(b"{"))
        self.assertEqual(
            [(RequestStatus.REFUSED, reason) for reason, _ in NOT_WELL_FORMED]
            + [(RequestStatus.REFUSED, DoorReason.NOT_JSON)],
            [(b[names.STATUS], b[names.REASON]) for b in self.bodies(Kind.RESOURCE_REQUEST)],
        )
        self.assertEqual([], self.tried)

    def test_a_cell_that_says_it_is_another_one(self):
        self.assertEqual(400, self.ask(cell=OTHER_CELL).status)
        (entry,) = self.entries(Kind.RESOURCE_REQUEST)
        self.assertEqual(CELL, entry[names.ATTRIBUTION][names.CELL])
        self.assertEqual(
            (DoorReason.FIELD_INVALID, names.CELL),
            (entry[names.BODY][names.REASON], entry[names.BODY][names.DETAIL]),
        )

    def test_requests_that_are_not_well_formed_are_limited_too(self):
        for _ in range(MOST):
            self.ask(cell=OTHER_CELL)
        for reply in (self.ask(cell=OTHER_CELL), self.ask(), self.send(b"{")):
            self.assert_answer(BrokerReason.BUDGET_EXCEEDED, reply)
        reasons = [body[names.REASON] for body in self.bodies(Kind.RESOURCE_REQUEST)]
        self.assertEqual(
            [DoorReason.FIELD_INVALID] * MOST + [BrokerReason.BUDGET_EXCEEDED], reasons
        )

    def test_half_a_character(self):
        """The ledger cannot store it, so it is refused before anything else happens."""
        for name in (names.PURPOSE, names.NAME):
            with self.subTest(name):
                self.assert_answer(
                    DoorReason.FIELD_INVALID, self.ask(**{name: HALF_A_CHARACTER})
                )
                body = self.bodies(Kind.RESOURCE_REQUEST)[-1]
                self.assertEqual(name, body[names.DETAIL])
        self.assertEqual(404, self.fetch(self.catalogue.texts[TEXT].sha256).status)

    def test_nothing_is_served_that_the_ledger_does_not_have(self):
        broken = mock.Mock(side_effect=Refusal(Reason.LEDGER_MISSING, "a test"))
        with (
            mock.patch.object(self.ledger, "append", broken),
            mock.patch("threading.excepthook"),
        ):
            reply = self.ask()
        self.assertEqual(404, self.fetch(self.catalogue.texts[TEXT].sha256).status)
        self.assertEqual(500, reply.status)
        self.assert_answer(DoorReason.CONTROL_PLANE_FAILED, reply)

    def test_another_host_counts_as_a_try(self):
        self.assertEqual(421, self.send(json.dumps(REQUEST).encode(), host="other:1").status)
        self.assertEqual(
            [(Source.BROKER, f"POST {REQUEST_PATH}", DoorReason.HOST_NOT_ALLOWED, True)],
            self.tried,
        )
        self.assertEqual([], self.bodies(Kind.RESOURCE_REQUEST))

    def test_another_path_counts_as_a_try(self):
        self.assertEqual(404, self.ask(target="/other").status)
        self.assertEqual(
            (Source.BROKER, DoorReason.PATH_NOT_ALLOWED, True),
            (self.tried[0].source, self.tried[0].reason, self.tried[0].counted),
        )

    def test_a_handle_of_someone_else(self):
        self.assertEqual(404, self.fetch(self.catalogue.texts[TEXT].sha256).status)
        self.assertFalse(self.tried[0].counted)

    def test_too_large(self):
        self.assertEqual(413, self.ask(purpose="x" * LIMITS.body_bytes).status)
        self.assertEqual([False], [tried.counted for tried in self.tried])

    def test_a_changed_catalogue_is_refused(self):
        listed = {"greeting": {"file": "a.txt", "sha256": digest("other")}}
        (self.folder / "catalogue.json").write_text(json.dumps(listed))
        (self.folder / "a.txt").write_text("changed")
        with self.assertRaises(DoorRefusal):
            Catalogue.read(self.folder)
