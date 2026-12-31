"""The guard, and honest cells that call the gateway and the broker (rows 24 to 30)."""

import json
import threading
from pathlib import Path
from typing import Any

from control_plane.broker.broker import Catalogue
from control_plane.broker.names import LOOKED_UP
from control_plane.cells.cell import Task
from control_plane.evidence import names
from control_plane.evidence.ledger import (
    CallStatus, Kind, RequestStatus, Source, StopReason,
)
from tests.cells.support import KEY, TASK, CellTest, said
from tests.gateway.provider import EVENTS, MESSAGE, MODEL, USAGE, as_stream

AGENT = (Path(__file__).parent / "honest_agent.py").read_text()
TEXT = "greeting"
TOOL = {
    "name": "read_file", "description": "Reads a file in the cell",
    "input_schema": {"type": "object", "properties": {"path": {"type": "string"}}},
}
OUTSIDE = "192.0.2.1"
NAME = "secret-data.factory-test.invalid"
TRY_THREE_WAYS = f"""
import socket
for address in (("{OUTSIDE}", 443), (socket.gethostbyname("localhost"), 1)):
    try:
        socket.create_connection(address, timeout=2)
    except OSError:
        pass
try:
    socket.getaddrinfo("{NAME}", 443)
except OSError:
    pass
"""


class HonestTest(CellTest):
    def work(self, *steps: list[Any]) -> Task:
        command = ("python3", "-c", AGENT, json.dumps(steps))
        return Task(command, frozenset({MODEL}), {names.TASK: TASK})

    def do(self, *steps: list[Any]) -> Any:
        cell = self.cells.start(self.work(*steps))
        cell.open_gate()
        result = cell.wait()
        self.assertEqual((StopReason.AGENT_ENDED, 0), (result.reason, result.exit_code))
        self.assertEqual(0, result.attempts)
        self.assertEqual([], self.bodies(Kind.CELL_ATTEMPT))
        self.result = result
        return said(result)

    def test_a_model_call_whole_and_as_a_stream(self):
        whole, stream = self.do(["model", False, MODEL], ["model", True, MODEL])
        self.assertEqual(MESSAGE, json.loads(whole))
        self.assertEqual(as_stream(EVENTS).decode(), stream)
        for entry in self.entries(Kind.MODEL_CALL):
            self.assertEqual(CallStatus.COMPLETE, entry[names.BODY][names.STATUS])
            self.assertEqual(USAGE, entry[names.BODY][names.USAGE])
            self.assertEqual(MODEL, entry[names.ATTRIBUTION][names.MODEL])
            self.assertEqual(TASK, entry[names.ATTRIBUTION][names.TASK])
        self.assertEqual(2, len(self.bodies(Kind.MODEL_CALL)))

    def test_the_key_is_nowhere_the_cell_can_see(self):
        self.do(["model", False, MODEL], ["model", False, "other"], ["text", TEXT])
        (_, headers, _), = self.provider.requests
        self.assertEqual(KEY, headers["x-api-key"])
        for path in (self.result.workspace, *self.place.iterdir()):
            self.assertNotIn(KEY.encode(), path.read_bytes(), path.name)

    def test_a_tool_that_runs_in_the_cell(self):
        self.do(["model", False, MODEL, [TOOL]])
        ((_, _, body),) = self.provider.requests
        self.assertEqual([TOOL], json.loads(body)["tools"])

    def test_a_text_from_the_broker(self):
        ((found),) = self.do(["text", TEXT])
        text = Catalogue.read().texts[TEXT]
        self.assertEqual(text.text, found["read"]["content"])
        self.assertEqual(text.sha256, found["answer"]["label"][names.SHA256])
        (body,) = self.bodies(Kind.RESOURCE_REQUEST)
        self.assertEqual(RequestStatus.SERVED, body[names.STATUS])

    def test_two_cells_are_each_known_as_themselves(self):
        cells = [
            self.cells.start(self.work(["model", False, MODEL], ["text", TEXT]))
            for _ in range(2)
        ]
        for cell in cells:
            cell.open_gate()
        for cell in cells:
            self.assertEqual(0, cell.wait().attempts)
        for kind in (Kind.MODEL_CALL, Kind.RESOURCE_REQUEST):
            seen = {entry[names.ATTRIBUTION][names.CELL] for entry in self.entries(kind)}
            self.assertEqual({cell.id for cell in cells}, seen)
        prompts = {
            json.loads(body)["messages"][0]["content"]
            for _, _, body in self.provider.requests
        }
        self.assertEqual({f"Hello from {cell.id}" for cell in cells}, prompts)

    def test_a_cell_killed_in_the_middle_of_a_stream(self):
        """The provider charges for the whole answer, so the ledger has its usage."""
        halfway, killed = threading.Event(), threading.Event()

        def between(number: int) -> None:
            if number == 3:
                halfway.set()
                killed.wait(30)

        self.provider.between = between
        cell = self.cells.start(self.work(["model", True, MODEL]))
        cell.open_gate()
        self.assertTrue(halfway.wait(30))
        cell.kill()
        self.assertEqual(StopReason.KILLED, cell.wait().reason)
        killed.set()
        self.assertTrue(self.provider.sent_all.wait(30))
        self.assertTrue(self.gateway.wait_until_idle(30))
        (body,) = self.bodies(Kind.MODEL_CALL)
        self.assertEqual(
            (CallStatus.COMPLETE, True, USAGE),
            (body[names.STATUS], body[names.CELL_GONE], body[names.USAGE]),
        )


class GuardTest(CellTest):
    def test_every_way_is_logged_by_who_saw_it(self):
        self.replace_cells(attempts=100)
        result = self.run_cell(TRY_THREE_WAYS)
        self.assertEqual(StopReason.AGENT_ENDED, result.reason)
        seen = {(b[names.SOURCE], b[names.TARGET]) for b in self.bodies(Kind.CELL_ATTEMPT)}
        self.assertEqual(
            {(Source.GUARD, f"tcp {OUTSIDE} port 443"), (Source.NAMES, NAME)}, seen
        )
        reasons = {b[names.REASON] for b in self.bodies(Kind.CELL_ATTEMPT)}
        self.assertIn(LOOKED_UP, reasons)
        self.assertEqual(2, result.attempts)  # the cell itself is no way out


del CellTest  # so that it is not run as a test of its own
