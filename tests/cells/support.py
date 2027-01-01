"""Real cells with throwaway keys and a stand-in provider.

The factory opens no gate while the firewall rule is missing. The switch for that is here
and only here: `CellsWithoutRule`.
"""

import json
import tarfile
import unittest
from pathlib import Path
from typing import Any

from control_plane.broker.broker import Broker, Catalogue
from control_plane.cells.cell import Cell, Cells, Result, Task
from control_plane.cells.errors import CellReason, CellRefusal
from control_plane.cells.policy import Policy
from control_plane.cells.runtime import Runtime
from control_plane.evidence import names
from control_plane.evidence.canonical import parse
from control_plane.evidence.ledger import LEDGER_FILE, FirewallRule, Ledger, verify_ledger
from control_plane.gateway.gateway import Gateway, Provider as Target
from control_plane.gateway.key import read_key
from control_plane.wire.http import Limits
from tests.evidence.support import EvidenceTest, make_key, public
from tests.gateway.provider import MODEL, Provider

KEY = "throwaway-test-key-0123456789"
TASK = "task-1"
AGENT_LOG = "./agent.log"


class CellWithoutRule(Cell):
    def _judge_rule(self, host_reached: bool) -> FirewallRule:
        return FirewallRule.MISSING if host_reached else FirewallRule.VERIFIED


class CellsWithoutRule(Cells):
    def _cell(self, cell_id: str, task: Task, attribution) -> Cell:
        return CellWithoutRule(self, cell_id, task, attribution)


def runtime_problem() -> str:
    try:
        Runtime().version()
    except CellRefusal as refusal:
        return f"no container runtime: {refusal}"
    return ""


@unittest.skipIf(runtime_problem(), runtime_problem())
class CellTest(EvidenceTest):
    cells_class: type[Cells] = CellsWithoutRule
    gateway_limits = Limits()

    def setUp(self) -> None:
        super().setUp()
        self.runtime = Runtime()  # looks from outside, and is not the one of the cells
        evidence_key = make_key(self.folder)
        self.public_key = public(evidence_key)
        self.place = self.folder / "ledger"
        self.ledger = Ledger.create(self.place, evidence_key, self.public_key, "machine-1")
        self.provider = Provider()
        self.addCleanup(self.provider.close)
        key = self.folder / "provider-key"
        key.touch(0o600)
        key.write_text(KEY)
        self.gateway = Gateway(
            self.ledger, Target.on_this_machine(self.provider.port), read_key(key),
            self.gateway_limits,
        )
        self.state = self.folder / "state"
        self.cells = self.make_cells()
        self.addCleanup(lambda: self.cells.close())

    def make_cells(self, policy: Policy = Policy.read(), **options: Any) -> Cells:
        broker = Broker(self.ledger, Catalogue.read())
        return self.cells_class(
            self.ledger, policy, self.gateway, broker, self.state, runtime=Runtime(), **options
        )

    def replace_cells(self, **changes: Any) -> None:
        """The same, with some limits changed."""
        self.cells.close()
        policy = Policy.read()
        limits = policy.limits._replace(**changes)
        self.cells = self.make_cells(policy._replace(limits=limits))

    def task(self, program: str) -> Task:
        command = ("python3", "-c", program)
        return Task(command, frozenset({MODEL}), {names.TASK: TASK})

    def run_cell(self, program: str) -> Result:
        cell = self.cells.start(self.task(program))
        cell.open_gate()
        return cell.wait()

    def assert_no_cell(self, reason: CellReason, call, *arguments) -> CellRefusal:
        with self.assertRaises(CellRefusal) as caught:
            call(*arguments)
        self.assertEqual(reason, caught.exception.reason, str(caught.exception))
        return caught.exception

    def bodies(self, kind: str) -> list[dict[str, Any]]:
        return [entry[names.BODY] for entry in self.entries(kind)]

    def entries(self, kind: str) -> list[dict[str, Any]]:
        verify_ledger(self.place, self.public_key)
        lines = Path(self.place / LEDGER_FILE).read_bytes().splitlines()
        return [e for e in map(parse, lines) if e[names.KIND] == kind]

    def assert_nothing_left(self) -> None:
        runtime = self.runtime
        for found in (runtime.cells(), runtime.networks(), runtime.volumes()):
            self.assertEqual([], [n for n in found if n.startswith(self.cells.prefix)])


def read_file(result: Result, name: str) -> bytes:
    """One file of a kept workspace, read without unpacking it."""
    with tarfile.open(result.workspace) as archive:
        file = archive.extractfile(name)
        assert file
        return file.read()


def said(result: Result) -> Any:
    """What the program in the cell printed, as JSON. No evidence of what happened."""
    return json.loads(read_file(result, AGENT_LOG))
