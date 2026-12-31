import json
from typing import Any

from control_plane.broker.broker import (
    CONTENT_PATH, REQUEST_PATH, TEST_TEXT, Broker, BrokerReason, Catalogue,
)
from control_plane.evidence import names
from control_plane.evidence.canonical import digest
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
LIMITS = Limits(head_bytes=4096, body_bytes=4096, request_seconds=1)


class BrokerTest(DoorTest):
    def setUp(self) -> None:
        super().setUp()
        self.catalogue = Catalogue.read()
        self.broker = Broker(self.ledger, self.catalogue, most_requests=MOST, limits=LIMITS)
        session = self.broker.session(self.visitor)
        self.door = Listener(HOME, 0, LOOPBACK, HOME, session.serve)
        self.addCleanup(self.door.close)

    def ask(self, target: str = REQUEST_PATH, **changes: Any) -> Reply:
        request = {k: v for k, v in {**REQUEST, **changes}.items() if v != "leave out"}
        body = json.dumps(request).encode()
        headers = {"content-type": "application/json"}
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
        for changes in (
            {"more": 1}, {"purpose": "leave out"}, {"task": "other"}, {"cell": "other"},
            {"max_bytes": "1"}, {"max_bytes": -1}, {"max_bytes": True}, {"kind": 1},
            {"name": ["a"]}, {"purpose": "x" * 301}, {"content_type": "text/html"},
        ):
            reply = self.ask(**changes)
            self.assertEqual(400, reply.status, changes)
            self.assertEqual("refused", reply.json()["status"])
        self.assertEqual([], self.tried)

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
