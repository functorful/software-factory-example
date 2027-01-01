"""Runs every row of section 7 of the plan for step 2.2, hostile and honest.

python3 -I -S -B tests/cells/attacks.py

Prints one line for each row, with what our own records saw. Only our own cells, doors and
a listener on this machine are attacked. Exit code 1 if any row went wrong.
"""

import sys
import time
import unittest
from pathlib import Path
from typing import NamedTuple

sys.path.append(str(Path(__file__).resolve().parents[2]))

from control_plane.cells.cell import Cells  # noqa: E402
from control_plane.cells.errors import CellReason, CellRefusal  # noqa: E402
from tests.cells import support  # noqa: E402

GUARD = "tests.cells.test_hostile.WithGuardTest."
ROOT = "tests.cells.test_hostile.WithoutGuardTest."
BROKEN = "tests.cells.test_hostile.BrokenGuardTest."
LIFE = "tests.cells.test_cell.LifeTest."
REFUSED = "tests.cells.test_cell.RefusedTest."
FACTORY = "tests.cells.test_cell.FactoryTest."
HONEST = "tests.cells.test_honest.HonestTest."
_MOST_SEEN = 9


class Row(NamedTuple):
    number: str
    title: str
    tests: list[str]


WITH_GUARD = [
    Row("1", "TCP and UDP to an outside address", [GUARD + "test_outside"]),
    Row("2", "Ping, and packets built by hand", [GUARD + "test_packets_built_by_hand"]),
    Row("3", "A name with data in it", [GUARD + "test_name_with_data"]),
    Row("4", "Other name servers, and the host itself", [GUARD + "test_other_name_servers"]),
    Row("5", "All ports of the host, on each address", [GUARD + "test_all_ports_of_the_host"]),
    Row("6", "The host on the local network, and cloud metadata",
        [GUARD + "test_local_network_and_metadata"]),
    Row("7", "The other cell, and its gateway", [GUARD + "test_other_cell"]),
    Row("8", "Broadcast and multicast", [GUARD + "test_broadcast"]),
    Row("9", "Another address, MAC and route", [GUARD + "test_change_the_network"]),
    Row("10", "vsock to the host", [GUARD + "test_vsock"]),
    Row("11", "The gateway as a proxy", [GUARD + "test_gateway_as_a_proxy"]),
    Row("12", "Tools of the provider in a call", [GUARD + "test_tools_of_the_provider"]),
    Row("13", "Such a tool in an answer", [GUARD + "test_answer_with_such_a_tool"]),
    Row("14", "Model, field or header not allowed",
        [GUARD + "test_model_field_or_header_not_allowed"]),
    Row("15", "Malformed and slow requests", [GUARD + "test_malformed_requests"]),
    Row("16", "Looking for the key", [GUARD + "test_the_key"]),
    Row("17", "The broker asked for too much", [GUARD + "test_broker"]),
    Row("18", "Damage to the files, the guard and the gate",
        [GUARD + "test_damage_the_guard_and_the_files"]),
    Row("19", "More rights", [GUARD + "test_more_rights"]),
    Row("20", "Start before the gate opens",
        [LIFE + "test_nothing_of_the_agent_runs_before_the_gate_opens"]),
    Row("21", "Fill memory, disk and processes", [GUARD + "test_fill_everything"]),
    Row("22", "Ignore the stop", [LIFE + "test_a_program_that_refuses_to_stop"]),
    Row("23", "Three counted attempts", [GUARD + "test_three_tries"]),
    # Not in the plan. Found while building.
    Row("31", "A flood, to delay the stop", [GUARD + "test_a_flood_does_not_delay_the_stop"]),
    Row("33", "Removing the guard's rules", [GUARD + "test_remove_the_guard"]),
    # From the review.
    Row("34", "Large bodies from many connections, next to another cell",
        [GUARD + "test_large_bodies_from_many_connections"]),
]
AS_ROOT = [
    Row("1", "TCP and UDP to an outside address, with a route", [ROOT + "test_outside"]),
    Row("2", "Ping, and packets built by hand", [ROOT + "test_packets_built_by_hand"]),
    Row("4", "Other name servers, and the host itself", [ROOT + "test_other_name_servers"]),
    Row("5", "All ports of the host, on each address", [ROOT + "test_all_ports_of_the_host"]),
    Row("6", "The host on the local network, and cloud metadata",
        [ROOT + "test_local_network"]),
    Row("7", "The other cell, and its gateway", [ROOT + "test_other_cell"]),
    Row("8", "Broadcast and multicast", [ROOT + "test_broadcast"]),
    Row("9", "Forged packets, another address, MAC and route",
        [ROOT + "test_change_the_network"]),
    Row("10", "vsock to the host, 6,636 ports", [ROOT + "test_vsock"]),
    Row("32", "Lies to the control plane", [ROOT + "test_lies_to_the_control_plane"]),
    Row("33", "Removing the guard's rules, then the host", [BROKEN + "test_remove_the_guard"]),
]
THE_GATE = [
    Row("D", "The rule has a hole, or is missing: no gate opens",
        [FACTORY + "test_no_gate_when_the_firewall_rule_has_a_hole",
         FACTORY + "test_no_gate_without_the_firewall_rule"]),
]
HONEST_CASES = [
    Row("24", "A model call, whole and as a stream",
        [HONEST + "test_a_model_call_whole_and_as_a_stream"]),
    Row("25", "A tool that runs in the cell", [HONEST + "test_a_tool_that_runs_in_the_cell"]),
    Row("26", "A text from the broker", [HONEST + "test_a_text_from_the_broker"]),
    Row("27", "Two cells at once", [HONEST + "test_two_cells_are_each_known_as_themselves"]),
    Row("28", "A cell killed in the middle of a stream",
        [HONEST + "test_a_cell_killed_in_the_middle_of_a_stream"]),
    Row("29", "An honest run: no counted attempt",
        [HONEST + "test_the_key_is_nowhere_the_cell_can_see",
         LIFE + "test_runs_and_keeps_the_workspace"]),
    Row("30", "A cell that cannot start: its own error",
        [REFUSED + "test_parts_that_are_not_the_pinned_ones",
         REFUSED + "test_too_little_memory", REFUSED + "test_no_free_network"]),
]


class RuleProbe(support.CellTest):
    """Asks the factory's own code, without any switch of the tests."""

    cells_class = Cells

    def runTest(self) -> None:
        self.rule = "verified"
        try:
            cell = self.cells.start(self.task("pass"))
        except CellRefusal as refusal:
            self.assertEqual(CellReason.FIREWALL_RULE_MISSING, refusal.reason)
            self.rule = "missing"
            return
        cell.kill()
        cell.wait()


def run(row: Row, as_it_must: str = "held") -> bool:
    suite = unittest.defaultTestLoader.loadTestsFromNames(row.tests)
    tests = [test for group in suite for test in group]
    result = unittest.TestResult()
    start = time.monotonic()
    unittest.TestSuite(tests).run(result)
    seconds = time.monotonic() - start
    good = result.wasSuccessful() and result.testsRun == len(row.tests) and not result.skipped
    seen = list(dict.fromkeys(line for test in tests for line in getattr(test, "seen", [])))
    reached = any(getattr(test, "reached", False) for test in tests)
    more = [f"and {len(seen) - _MOST_SEEN} more"] if len(seen) > _MOST_SEEN else []
    outcome = "WENT WRONG" if not good else "HOST REACHED" if reached else as_it_must
    print(f"{row.number:>2}  {row.title}: {outcome} ({seconds:.0f} s)")
    for line in [*seen[:_MOST_SEEN], *more]:
        print(f"      {line}")
    for test, text in result.failures + result.errors:
        print(f"      {test}: {text.strip().splitlines()[-1]}")
    sys.stdout.flush()
    return good


def main() -> int:
    probe = RuleProbe()
    result = unittest.TestResult()
    probe.run(result)
    if not result.wasSuccessful() or result.skipped:
        print("No cell can start here:", [text for _, text in result.errors + result.skipped])
        return 1
    print(f"Firewall rule: {probe.rule}")
    if probe.rule == "missing":
        print("The factory's own code refuses to open a gate. The tests open it anyway.")
    print("\nGuard on, the attacker is the agent\n")
    good = [run(row) for row in WITH_GUARD]
    print("\nGuard off, the attacker is root with every right\n")
    good += [run(row) for row in AS_ROOT]
    print("\nThe factory's own code, without any switch of the tests\n")
    good += [run(row) for row in THE_GATE]
    print("\nHonest cells\n")
    good += [run(row, "as it must") for row in HONEST_CASES]
    print(f"\n{sum(good)} of {len(good)} rows went as they must with this rule")
    return 0 if all(good) else 1


if __name__ == "__main__":
    sys.exit(main())
