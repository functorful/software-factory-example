"""The check from outside, with a runtime that says one wrong thing at a time. No cell runs."""

import copy
import unittest
from pathlib import Path
from types import SimpleNamespace
from typing import Any

from control_plane.cells.cell import WORKSPACE, Cell, Task
from control_plane.cells.errors import CellReason, CellRefusal
from control_plane.cells.policy import Policy
from control_plane.cells.runtime import OWN_KERNEL

POLICY = Policy.read()
PREFIX = "fsf-test-"
CELL_ID = "cell-1"
NAME = PREFIX + CELL_ID
GATEWAY, ADDRESS = "10.213.0.1", "10.213.0.2"
SUBNET, SUBNET_V6 = POLICY.subnets[0]
OTHER = "other"
MIB = 1024 * 1024

CELL = {
    "configuration": {
        "image": {"descriptor": {"digest": POLICY.image_digest}},
        "runtimeHandler": OWN_KERNEL,
        "readOnly": True,
        "capAdd": sorted(Cell._rights),
        "capDrop": ["ALL"],
        "networks": [{"network": NAME}],
        "mounts": [{"destination": "/scratch"}, {"destination": WORKSPACE}],
        "publishedPorts": [],
        "publishedSockets": [],
        "ssh": False,
        "virtualization": False,
        "rosetta": False,
        "resources": {"memoryInBytes": POLICY.limits.memory_mib * MIB},
    },
    "status": {"networks": [{"ipv4Address": f"{ADDRESS}/24", "ipv4Gateway": GATEWAY}]},
}
NETWORK = {
    "configuration": {"mode": "hostOnly"},
    "status": {"ipv4Subnet": SUBNET, "ipv6Subnet": SUBNET_V6},
}
# What the refusal names, where the runtime says it, and the wrong value.
WRONG = [
    ("image", ("image", "descriptor", "digest"), "sha256:" + "1" * 64),
    ("isolation", ("runtimeHandler",), OTHER),
    ("read-only", ("readOnly",), False),
    ("rights", ("capAdd",), [*Cell._rights, "CAP_SYS_ADMIN"]),
    ("dropped", ("capDrop",), []),
    ("networks", ("networks",), [{"network": NAME}, {"network": "default"}]),
    ("mounts", ("mounts",), [*CELL["configuration"]["mounts"], {"destination": "/host"}]),
    ("published", ("publishedPorts",), [{"hostPort": 1}]),
    ("published", ("publishedSockets",), [{"hostPath": "/x"}]),
    ("open to the host", ("ssh",), True),
    ("open to the host", ("virtualization",), True),
    ("open to the host", ("rosetta",), True),
    ("memory", ("resources", "memoryInBytes"), 2 * POLICY.limits.memory_mib * MIB),
]
WRONG_NETWORK = [
    ("network mode", ("configuration", "mode"), "nat"),
    ("subnets", ("status", "ipv4Subnet"), "192.0.2.0/24"),
    ("subnets", ("status", "ipv6Subnet"), "2001:db8::/64"),
]


def changed(whole: dict[str, Any], path: tuple[str, ...], value: Any) -> dict[str, Any]:
    result = copy.deepcopy(whole)
    part = result
    for name in path[:-1]:
        part = part[name]
    part[path[-1]] = value
    return result


class OutsideTest(unittest.TestCase):
    def check(self, cell: dict[str, Any], network: dict[str, Any]) -> Cell:
        runtime = SimpleNamespace(
            cells=lambda: {NAME: cell}, networks=lambda: {NAME: network},
        )
        cells = SimpleNamespace(
            prefix=PREFIX, policy=POLICY, runtime=runtime, ledger=None, workspaces=Path(),
        )
        made = Cell(cells, CELL_ID, Task(("true",)), {})
        made.gateway_address, made._subnets = GATEWAY, [SUBNET, SUBNET_V6]
        made._check_from_outside()
        return made

    def assert_noticed(self, what: str, cell: dict[str, Any], network: dict[str, Any]) -> None:
        with self.assertRaises(CellRefusal) as caught:
            self.check(cell, network)
        self.assertEqual(
            (CellReason.NOT_AS_ASKED, what), (caught.exception.reason, caught.exception.detail)
        )

    def test_a_cell_that_is_as_asked(self):
        self.assertEqual(ADDRESS, self.check(CELL, NETWORK).address)

    def test_one_wrong_value_at_a_time(self):
        for what, path, value in WRONG:
            with self.subTest(what, path=path):
                self.assert_noticed(
                    what, changed(CELL, ("configuration", *path), value), NETWORK
                )

    def test_one_wrong_value_of_the_network(self):
        for what, path, value in WRONG_NETWORK:
            with self.subTest(what, path=path):
                self.assert_noticed(what, CELL, changed(NETWORK, path, value))

    def test_another_gateway(self):
        cell = copy.deepcopy(CELL)
        cell["status"]["networks"][0]["ipv4Gateway"] = "10.213.0.3"
        self.assert_noticed("gateway", cell, NETWORK)
