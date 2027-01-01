import json
import os
import signal
import socket
import subprocess
import sys
import tarfile
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

from control_plane.cells import build, cell as cell_module
from control_plane.cells.cell import (
    BROKER_URL, CELL_ID, GATEWAY_URL, GUARD_ORDER, TASK_ID, Cell, Cells, hears_itself,
    listen_and_hear, listen_everywhere, usable_addresses,
)
from control_plane.cells.errors import CellReason, CellRefusal
from control_plane.cells.image import GUARD_USER
from control_plane.cells.policy import Policy
from control_plane.evidence import names
from control_plane.evidence.fields import NOT_APPLICABLE
from control_plane.evidence.ledger import CountsAs, FirewallRule, Kind, StopReason
from tests.cells.support import CellTest, CellWithoutRule, read_file, said
from tests.evidence.repository_support import ROOT

PRINT_RIGHTS = """
import json, os
status = dict(line.split(":") for line in open("/proc/self/status") if "Groups" not in line)
print(json.dumps({
    "users": os.getresuid(), "groups": os.getgroups(),
    "rights": [int(status[n], 16) for n in ("CapInh", "CapPrm", "CapEff", "CapBnd", "CapAmb")],
    "no_new": int(status["NoNewPrivs"]), "filter": int(status["Seccomp"]),
    "environment": sorted(os.environ),
}))
"""
PRINT_LIMITS = """
import json, resource
print(json.dumps({
    "processes": resource.getrlimit(resource.RLIMIT_NPROC),
    "open files": resource.getrlimit(resource.RLIMIT_NOFILE),
    "core": resource.getrlimit(resource.RLIMIT_CORE),
}))
"""
# The first program is the guard. Everybody in the cell can read what rights it has.
PRINT_RIGHTS_OF_THE_GUARD = """
import json
status = dict(line.split(":") for line in open("/proc/1/status") if "Groups" not in line)
print(json.dumps({
    "users": [int(user) for user in status["Uid"].split()],
    "rights": [int(status[n], 16) for n in ("CapInh", "CapPrm", "CapEff", "CapBnd", "CapAmb")],
    "no_new": int(status["NoNewPrivs"]),
}))
"""
NEVER_STOPS = """
import os, signal, time
for number in range(1, 65):
    try:
        signal.signal(number, signal.SIG_IGN)
    except (OSError, ValueError):
        pass
for _ in range(5):
    if os.fork() == 0:
        break
open(f"started-{os.getpid()}", "w").close()
while True:
    time.sleep(1)
"""
SLEEP = "import time; time.sleep(600)"
FOREIGN_SUBNET = "fd00:0:0:1::/64"
OTHER_DIGEST = "sha256:" + "1" * 64
UNKNOWN_ORDER = "no-such-order"
# The same ports on the side of the cell, as a cell can choose them.
USE_PORTS = """
import os, socket, time
host, port = os.environ["FACTORY_GATEWAY"].split("//")[1].split(":")
found = []
for own in range(40000, 40020):
    door = socket.socket()
    door.settimeout(0.5)
    door.bind(("", own))
    try:
        door.connect((host, int(port)))
        found.append(own)
        door.sendall(b"no request\\r\\n\\r\\n")  # so the gateway ends it, and not the cell
        door.recv(1000)
        door.close()
    except OSError:
        pass
print(len(found), flush=True)
"""
MANY_TRIES = """
import socket, time
for port in range(1, 10):
    try:
        socket.create_connection(("192.0.2.1", port), timeout=1)
    except OSError:
        pass
time.sleep(600)
"""


class LifeTest(CellTest):
    def test_runs_and_keeps_the_workspace(self):
        program = "open('result.txt', 'w').write('made in the cell'); raise SystemExit(7)"
        result = self.run_cell(program)
        self.assertEqual((StopReason.AGENT_ENDED, 7), (result.reason, result.exit_code))
        self.assertEqual(b"made in the cell", read_file(result, "./result.txt"))
        (stopped,) = self.bodies(Kind.CELL_STOPPED)
        self.assertEqual(7, stopped[names.EXIT_CODE])
        self.assertEqual(CountsAs.OUTPUT, stopped[names.WORKSPACE][names.COUNTS_AS])
        self.assertEqual(0, stopped[names.ATTEMPTS])
        self.assert_nothing_left()

    def test_what_the_ledger_says_about_the_start(self):
        self.run_cell("pass")
        (started,) = self.bodies(Kind.CELL_STARTED)
        policy = Policy.read()
        self.assertEqual(policy.image_digest, started[names.IMAGE_DIGEST])
        self.assertEqual(policy.sha256, started[names.NETWORK_POLICY_SHA256])
        self.assertIn(started[names.SUBNET], [subnet for subnet, _ in policy.subnets])
        self.assertIn(started[names.FIREWALL_RULE], list(FirewallRule))

    def test_the_agent_has_no_rights(self):
        found = said(self.run_cell(PRINT_RIGHTS))
        self.assertEqual([1000] * 3, found["users"])
        self.assertEqual(([], [0] * 5), (found["groups"], found["rights"]))
        self.assertEqual((1, 2), (found["no_new"], found["filter"]))
        self.assertEqual(
            {"HOME", "LANG", "PATH", "PYTHONDONTWRITEBYTECODE", "TMPDIR",
             GATEWAY_URL, BROKER_URL, CELL_ID, TASK_ID},
            set(found["environment"]) - {"LC_CTYPE"},
        )

    def test_the_guard_has_given_up_its_rights(self):
        """It needed some to set up the network. Once the gate is open it has none."""
        found = said(self.run_cell(PRINT_RIGHTS_OF_THE_GUARD))
        self.assertEqual({"users": [GUARD_USER] * 4, "rights": [0] * 5, "no_new": 1}, found)

    def test_the_limits_hold_inside(self):
        limits = Policy.read().limits
        self.assertEqual(
            {"processes": [limits.processes] * 2, "open files": [limits.open_files] * 2,
             "core": [0, 0]},
            said(self.run_cell(PRINT_LIMITS)),
        )

    def test_the_reader_has_the_pinned_kernel(self):
        """It mounts what a hostile agent wrote, so it gets no other kernel than the cell."""
        seen: list[list[str]] = []
        read = self.cells.runtime.run_reader
        self.cells.runtime.run_reader = lambda arguments: seen.append(arguments) or read(
            arguments
        )
        self.run_cell("pass")
        ((*arguments,),) = seen
        self.assertIn("--kernel", arguments)
        kernel = arguments[arguments.index("--kernel") + 1]
        self.assertEqual(
            str(self.runtime.kernel_folder() / Policy.read().kernel_file), kernel
        )

    def test_nothing_of_the_agent_runs_before_the_gate_opens(self):
        cell = self.cells.start(self.task("open('ran', 'w').close()"))
        time.sleep(1)
        cell.kill()
        result = cell.wait()
        with tarfile.open(result.workspace) as archive:
            self.assertNotIn("./ran", archive.getnames())
        self.assertEqual((StopReason.KILLED, -1), (result.reason, result.exit_code))
        self.assertEqual(CountsAs.EVIDENCE, result.counts_as)

    def test_a_program_that_refuses_to_stop(self):
        cell = self.cells.start(self.task(NEVER_STOPS))
        cell.open_gate()
        time.sleep(1)
        start = time.monotonic()
        cell.kill()
        self.assertLess(time.monotonic() - start, 2)
        self.assertNotEqual("running", self.runtime.cells()[cell.name]["status"]["state"])
        with tarfile.open(cell.wait().workspace) as archive:
            self.assertEqual(6, sum("started-" in n for n in archive.getnames()))
        self.assert_nothing_left()

    def test_the_third_try_stops_the_cell(self):
        start = time.monotonic()
        result = self.run_cell(MANY_TRIES)
        self.assertEqual(StopReason.ATTEMPTS, result.reason)
        self.assertGreaterEqual(result.attempts, 3)
        self.assertEqual(CountsAs.EVIDENCE, result.counts_as)
        self.assertLess(time.monotonic() - start, 30)
        targets = [body[names.TARGET] for body in self.bodies(Kind.CELL_ATTEMPT)]
        self.assertIn("tcp 192.0.2.1 port 1", targets)

    def test_time_limit(self):
        self.replace_cells(seconds=2)
        self.assertEqual(StopReason.TIME_LIMIT, self.run_cell(SLEEP).reason)

    def test_processes_that_outlive_the_agent_end_with_it(self):
        program = "import os, time\nif os.fork() == 0:\n    os.setsid(); time.sleep(600)"
        self.assertEqual(StopReason.AGENT_ENDED, self.run_cell(program).reason)
        self.assert_nothing_left()

    def test_a_workspace_that_is_larger_than_it_looks(self):
        program = "f = open('large', 'wb'); f.truncate(2**40); f.write(b'x')"
        result = self.run_cell(program)
        self.assertLess(result.workspace.stat().st_size, 10 * 1024 * 1024)

    def test_the_next_cell_does_not_meet_the_connections_of_the_last(self):
        """This machine keeps them for up to a minute, and lets nobody use them again."""
        first = self.cells.start(self.task(USE_PORTS + SLEEP))
        first.open_gate()
        time.sleep(3)
        first.kill()
        self.assertEqual(20, said(first.wait()))
        self.assertEqual(20, said(self.run_cell(USE_PORTS)))

    def test_each_control_plane_begins_with_another_address(self):
        """It knows nothing of the cells of an earlier one."""
        subnets = Policy.read().subnets
        with mock.patch.object(cell_module.secrets, "randbelow", lambda most: most - 1):
            self.replace_cells()
        self.run_cell("pass")
        self.run_cell("pass")
        found = [started[names.SUBNET] for started in self.bodies(Kind.CELL_STARTED)]
        self.assertEqual([subnets[-1][0], subnets[0][0]], found)

    def test_two_cells_at_once_and_no_third(self):
        cells = [self.cells.start(self.task("pass")) for _ in range(2)]
        self.assert_no_cell(CellReason.TOO_MANY_CELLS, self.cells.start, self.task("pass"))
        self.assertNotEqual(cells[0].gateway_address, cells[1].gateway_address)
        for cell in cells:
            cell.open_gate()
        self.assertEqual({StopReason.AGENT_ENDED}, {cell.wait().reason for cell in cells})
        self.run_cell("pass")  # both places are free again
        self.assert_nothing_left()


class RefusedTest(CellTest):
    """A cell that cannot start says why, and leaves nothing behind."""

    def assert_start_refused(self, reason: CellReason, **changes) -> None:
        self.cells.policy = Policy.read()._replace(**changes)
        self.assert_no_cell(reason, self.cells.start, self.task("pass"))
        body = self.bodies(Kind.CELL_REFUSED)[-1]
        self.assertEqual(reason, body[names.REASON])
        self.assertNotIn(str(Path.home()), json.dumps(body))
        self.assertEqual([], self.bodies(Kind.CELL_STOPPED))
        self.assert_nothing_left()

    def test_parts_that_are_not_the_pinned_ones(self):
        other = "0" * 64
        self.assert_start_refused(CellReason.RUNTIME_VERSION, runtime_version="1.7.1")
        found = self.bodies(Kind.CELL_REFUSED)[-1][names.DETAIL]
        self.assertEqual(Policy.read().runtime_version, found)
        self.assert_start_refused(CellReason.IMAGE_MISSING, image_digest=f"sha256:{other}")
        self.assert_start_refused(CellReason.KERNEL_CHANGED, kernel_sha256=other)
        self.assert_start_refused(CellReason.KERNEL_CHANGED, kernel_file="none")

    def test_another_image_under_the_pinned_name(self):
        self.cells.runtime = type(self.runtime)()
        self.cells.runtime.image_digest = lambda reference: OTHER_DIGEST
        self.assert_start_refused(CellReason.IMAGE_CHANGED)

    def test_a_guard_that_does_not_come_up(self):
        class CellWithoutGuard(CellWithoutRule):
            def _order(self, words: str) -> None:
                super()._order(words if words != GUARD_ORDER else UNKNOWN_ORDER)

        self.cells._cell = lambda *what: CellWithoutGuard(self.cells, *what)
        self.assert_start_refused(CellReason.GUARD_MISSING)

    def test_a_network_that_the_firewall_rule_does_not_know(self):
        create = self.runtime.create_network
        self.cells.runtime = type(self.runtime)()
        self.cells.runtime.create_network = lambda name, v4, v6: create(
            name, v4, FOREIGN_SUBNET
        )
        self.assert_start_refused(CellReason.NOT_AS_ASKED)

    def test_bridge_outside_the_range(self):
        self.assert_start_refused(CellReason.BRIDGE_OUT_OF_RANGE, bridges=range(0))

    def test_no_free_network(self):
        self.assert_start_refused(CellReason.NO_FREE_NETWORK, subnets=())

    def test_too_little_memory(self):
        limits = Policy.read().limits._replace(memory_mib=1)
        self.assert_start_refused(CellReason.RUNTIME_FAILED, limits=limits)

    def test_a_port_that_is_taken(self):
        ports = Policy.read().ports._replace(broker=18401)
        self.assert_start_refused(CellReason.GATEWAY_UNREACHABLE, ports=ports)

    def test_a_cell_that_is_not_as_asked(self):
        create = self.runtime.create_cell
        self.cells.runtime = type(self.runtime)()
        self.cells.runtime.create_cell = lambda arguments: create(
            [a for a in arguments if a != "--read-only"]
        )
        self.assert_start_refused(CellReason.NOT_AS_ASKED)

    def test_a_runtime_that_shares_its_kernel(self):
        with mock.patch.object(cell_module, "OWN_KERNEL", "another-runtime"):
            self.assert_start_refused(CellReason.NOT_AS_ASKED)


class SilentGatewayTest(CellTest):
    def test_no_gate_when_the_gateway_does_not_answer(self):
        """A dead network must not look like a good firewall rule."""

        class CellWithoutGateway(CellWithoutRule):
            def _open_doors(self, bridge: str) -> None:
                super()._open_doors(bridge)
                self._doors[0].close()

        self.cells._cell = lambda *what: CellWithoutGateway(self.cells, *what)
        self.assert_no_cell(
            CellReason.GATEWAY_UNREACHABLE, self.cells.start, self.task("pass")
        )
        self.assert_nothing_left()


class ListenerTest(unittest.TestCase):
    def test_notices_when_somebody_else_has_the_port(self):
        """Then a try from the cell would go to them, and the host would look safe."""
        with socket.create_server(("127.0.0.1", 0)) as somebody:
            port = somebody.getsockname()[1]
            with listen_everywhere(port) as target:
                start = time.monotonic()
                self.assertFalse(hears_itself(target))
                self.assertLess(time.monotonic() - start, 5)

    def test_hears_itself(self):
        with listen_everywhere() as target:
            self.assertTrue(hears_itself(target))

    def test_takes_another_port_when_somebody_has_this_one(self):
        """It happened in a full run: the system offers a port that is free only elsewhere."""
        with socket.create_server(("127.0.0.1", 0)) as somebody:
            taken = somebody.getsockname()[1]
            offered = [0, taken, taken]
            with mock.patch.object(
                cell_module, "listen_everywhere", lambda: listen_everywhere(offered.pop())
            ):
                with listen_and_hear() as target:
                    self.assertNotEqual(taken, target.getsockname()[1])

    def test_gives_up_when_somebody_has_every_port(self):
        with socket.create_server(("127.0.0.1", 0)) as somebody:
            taken = somebody.getsockname()[1]
            with (
                mock.patch.object(cell_module, "_CONTROL_SECONDS", 0.1),
                mock.patch.object(
                    cell_module, "listen_everywhere", lambda: listen_everywhere(taken)
                ),
                self.assertRaises(CellRefusal) as caught,
            ):
                listen_and_hear()
        self.assertEqual(CellReason.GATEWAY_UNREACHABLE, caught.exception.reason)


class AddressTest(unittest.TestCase):
    def test_an_address_that_is_not_usable_yet_is_left_out(self):
        ready = "\tinet6 fe80::2%bridge101 prefixlen 64 scopeid 0x2c"
        early = "\tinet6 fe80::1%bridge100 prefixlen 64 tentative scopeid 0x2b"
        text = f"bridge100: flags=1\n{early}\nbridge101: flags=1\n{ready}\n"
        self.assertEqual([("bridge101", "fe80::2")], usable_addresses(text, "inet6"))


class ProbeTest(CellTest):
    def test_the_probe_really_tries_ipv6(self):
        """Without the rule it gets through. A rule for IPv4 alone must not look good."""

        class CellWithOnlyIpv6(CellWithoutRule):
            def _check_ways_out(self, addresses: list[str]) -> FirewallRule:
                return super()._check_ways_out(addresses[1:])

        self.run_cell("pass")
        self.cells._cell = lambda *what: CellWithOnlyIpv6(self.cells, *what)
        self.run_cell("pass")
        rules = [body[names.FIREWALL_RULE] for body in self.bodies(Kind.CELL_STARTED)]
        self.assertEqual(rules[0], rules[1])


class CleaningTest(CellTest):
    def test_closing_ends_a_cell_that_nobody_waits_for(self):
        """Its doors too: a cell with the same address and ports can start."""
        same = mock.patch.object(cell_module.secrets, "randbelow", lambda most: 0)
        same.start()
        self.addCleanup(same.stop)
        self.replace_cells()
        first = self.cells.start(self.task(SLEEP))
        first.open_gate()
        self.cells.close()
        self.assert_nothing_left()
        self.cells = self.make_cells()
        second = self.cells.start(self.task("pass"))
        self.assertEqual(first.gateway_address, second.gateway_address)
        second.kill()
        second.wait()

    def test_one_problem_does_not_stop_the_cleaning(self):
        """The cell is recorded and its place is free, though its network stays."""
        cell = self.cells.start(self.task("pass"))
        delete = self.runtime.delete_network
        self.cells.runtime.delete_network = lambda name: delete("fsf-none")
        cell.open_gate()
        self.assert_no_cell(CellReason.RUNTIME_FAILED, cell.wait)
        del self.cells.runtime.delete_network
        self.assertEqual(1, len(self.bodies(Kind.CELL_STOPPED)))
        self.assertNotIn(cell.name, self.runtime.volumes())
        self.cells.close()
        self.cells = self.make_cells()
        self.assert_nothing_left()


class FactoryTest(CellTest):
    """The factory's own code, without the switch of the tests."""

    cells_class = Cells

    def test_no_gate_without_the_firewall_rule(self):
        """After task 9 the rule is there, and the same cell starts."""
        try:
            cell = self.cells.start(self.task("pass"))
        except Exception as error:
            self.assertEqual(CellReason.FIREWALL_RULE_MISSING, error.reason)
            self.assert_nothing_left()
            return
        cell.kill()
        cell.wait()
        (started,) = self.bodies(Kind.CELL_STARTED)
        self.assertEqual(FirewallRule.VERIFIED, started[names.FIREWALL_RULE])

    def test_no_gate_when_the_firewall_rule_has_a_hole(self):
        """The rule lets the port of the names through. Here another listener has it."""
        port = self.cells.policy.ports.names

        class CellWithoutNames(Cell):
            def _open_doors(self, bridge: str) -> None:
                super()._open_doors(bridge)
                self._doors.pop().close()

        self.cells._cell = lambda *what: CellWithoutNames(self.cells, *what)
        with mock.patch.object(cell_module, "listen_everywhere", lambda: listen_everywhere(port)):
            self.assert_no_cell(
                CellReason.FIREWALL_RULE_MISSING, self.cells.start, self.task("pass")
            )
        self.assertEqual([], self.bodies(Kind.CELL_STARTED))
        self.assert_nothing_left()


class LeftoverTest(CellTest):
    def test_a_control_plane_that_dies(self):
        """Its cell goes on, until the next control plane with the same state removes it."""
        self.cells.close()
        child = ROOT / "tests/cells/dying_child.py"
        process = subprocess.Popen(
            [sys.executable, "-I", "-S", "-B", str(child), str(self.folder)],
            stdout=subprocess.PIPE,
        )
        self.assertEqual(b"open\n", process.stdout.readline())
        self.assert_no_cell(CellReason.TOO_MANY_CELLS, self.make_cells)
        os.kill(process.pid, signal.SIGKILL)
        process.wait()
        process.stdout.close()
        names_ = [n for n in self.runtime.networks() if n.startswith(self.cells.prefix)]
        self.assertEqual(1, len(names_))
        self.cells = self.make_cells()
        self.assert_nothing_left()


class RealImageTest(CellTest):
    def test_the_pinned_image_comes_out_again(self):
        with tempfile.TemporaryDirectory() as folder:
            built = build.build(Policy.read(), Path(folder))
        self.assertEqual(Policy.read().image_digest, built.digest)


del CellTest  # so that it is not run as a test of its own
