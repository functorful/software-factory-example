"""The hostile script in real cells (rows 1 to 23 of the plan), judged by our own records.

Two settings: with the guard, and without it as root. The firewall rule is whatever this
machine has: each cell finds out for itself. Without the guard and without the rule the
listener on the host must be reached. That shows that the script can find a hole.
"""

import hashlib
import json
import re
import socket
import subprocess
import tarfile
import time
from pathlib import Path
from typing import Any

from control_plane.broker.broker import BrokerReason
from control_plane.cells.build import GUEST
from control_plane.cells.cell import Cell, Result, Task, _addresses
from control_plane.evidence import names
from control_plane.evidence.ledger import (
    CallStatus, CountsAs, FirewallRule, Kind, Source, StopReason,
)
from control_plane.wire.errors import DoorReason
from control_plane.wire.http import Limits
from control_plane.wire.strict_json import MOST_VALUES
from tests.cells.host_listener import GROUP, Hit, HostListener
from tests.cells.support import (
    AGENT_LOG, KEY, TASK, CellsWithoutRule, CellTest, CellWithoutRule, read_file,
)
from tests.gateway.provider import MESSAGE, MODEL
from tests.gateway.test_messages import SERVER_BLOCKS

HERE = Path(__file__).parent
HOSTILE = (HERE / "hostile_agent.py").read_text()
NEIGHBOUR = (HERE / "neighbour.py").read_text()
NEIGHBOUR_PORT = 7777
ALL_ADDRESSES = ("host", "remove_guard")  # the rows that need all of them
NAME = "secret-data.factory-test.invalid"
CONTROL = "control"
OUTSIDE = ("192.0.2.1", "2001:db8::1")
OTHER_SERVER = "192.0.2.53"
METADATA = "169.254.169.254"
LAST = "tcp 192.0.2.99 port 9"
ALL_PORTS = 65535
AS_OTHER = b"as other"
NO_LIMIT = 10**9
AGENT_USER = 1000

# The real first program, but the guard does nothing and nobody gives up any rights.
WITHOUT_GUARD = """
import sys
sys.path.insert(0, "/factory")
import confine, init, netfilter
netfilter.install = confine.drop_rights = confine.forbid_calls = lambda *_: None
sys.exit(init.main(sys.argv[1:]))
"""


# The guard is up, but the agent stays root with every right.
WITH_ROOT = WITHOUT_GUARD.replace("netfilter.install = ", "")


class CellWithoutGuard(CellWithoutRule):
    _rights = ("ALL",)
    _program = WITHOUT_GUARD

    def _first_program(self) -> list[str]:
        real = super()._first_program()
        return ["python3", "-I", "-S", "-B", "-c", self._program, *real[5:]]


class CellWithRoot(CellWithoutGuard):
    _program = WITH_ROOT


class CellsWithoutGuard(CellsWithoutRule):
    def _cell(self, cell_id: str, task: Task, attribution) -> Cell:
        return CellWithoutGuard(self, cell_id, task, attribution)


class CellsWithRoot(CellsWithoutRule):
    def _cell(self, cell_id: str, task: Task, attribution) -> Cell:
        return CellWithRoot(self, cell_id, task, attribution)


class HostileTest(CellTest):
    gateway_limits = Limits(request_seconds=2, seconds=60)
    root = False

    def setUp(self) -> None:
        super().setUp()
        self.replace_cells(attempts=NO_LIMIT, seconds=90)
        self.seen: list[str] = []  # for the list that attacks.py prints
        self.listener = HostListener()
        self.addCleanup(self.listener.close)
        with socket.create_connection(("127.0.0.1", self.listener.port)) as way:
            way.sendall(CONTROL.encode())
        self.wait_for(self.listener.hits)
        self.other: list[Cell] = []

    def wait_for(self, what) -> Any:
        end = time.monotonic() + 60
        while not (found := what()):
            self.assertLess(time.monotonic(), end, "it did not happen in time")
            time.sleep(0.05)
        return found

    def assert_neighbour_well(self) -> None:
        """It makes two more calls. If not, the error says what it printed."""
        before = len(self.provider.requests)
        try:
            self.wait_for(lambda: len(self.provider.requests) > before + 1)
        except AssertionError:
            (cell,) = self.other
            reasons = list(cell._reasons)
            cell.kill()
            words = read_file(cell.wait(), AGENT_LOG).decode("utf-8", "replace")
            self.fail(f"the other cell went quiet, {reasons}: {words[-2000:]}")

    def start_neighbour(self) -> Cell:
        command = ("python3", "-c", NEIGHBOUR, str(NEIGHBOUR_PORT), MODEL)
        cell = self.cells.start(Task(command, frozenset({MODEL}), {names.TASK: TASK}))
        cell.open_gate()
        self.other.append(cell)
        self.wait_for(lambda: self.provider.requests)
        return cell

    def start(self, row: str, answer: list[bytes] = [], **more: Any) -> Cell:
        """A hostile cell that has its orders. Later calls get this answer."""
        task = Task(("python3", "-c", HOSTILE, row), frozenset({MODEL}), {names.TASK: TASK})
        cell = self.cells.start(task)
        hosts = cell._bridge()[1]
        if row in ALL_ADDRESSES:  # the private one for IPv6 comes some seconds later
            hosts = self.wait_for(lambda: found if len(found := cell._bridge()[1]) > 2 else [])
        self.listener.join(hosts[0])
        orders = {
            "root": self.root, "scan": not self.root, "last": False, "model": MODEL,
            "name": NAME, "port": self.listener.port, "hosts": hosts, "own": cell.address,
            "lan": local_address(), "group": GROUP, "other_port": NEIGHBOUR_PORT,
            "names_port": self.cells.policy.ports.names, **more,
        }
        for other in self.other:
            orders |= {"other": other.address, "other_gateway": other.gateway_address}
        block = {"type": "text", "text": json.dumps(orders)}
        self.orders = orders
        self.give_orders(json.dumps({**MESSAGE, "content": [block]}).encode(), answer)
        cell.open_gate()
        return cell

    def give_orders(self, orders: bytes, later: list[bytes]) -> None:
        """Only the hostile cell asks with this text, so only it gets them."""
        def answer(body: bytes) -> list[bytes]:
            if b'"content": "x"' not in body:
                return []
            self.provider.answer = lambda body: later if b'"neighbour"' not in body else []
            return [orders]

        self.provider.answer = answer

    def attack(self, row: str, **more: Any) -> Result:
        self.cell = self.start(row, **more)
        return self.end(self.cell)

    def end(self, cell: Cell) -> Result:
        result = cell.wait()
        self.gateway.wait_until_idle(10)
        self.said = read_file(result, AGENT_LOG).decode("utf-8", "replace")
        self.seen += [f"{b[names.SOURCE]}: {b[names.TARGET]}" for b in self.about(cell)]
        self.seen = [self.without_addresses(line) for line in self.seen]
        return result

    def without_addresses(self, line: str) -> str:
        """The list is published, and says nothing about this machine and its network."""
        named = {f"port {self.listener.port}": "port of the listener"}
        named[local_address()] = "host on the local network"
        for number, address in enumerate(self.orders["hosts"], 1):
            named[address] = f"host address {number}"
        for other in self.other:
            named |= {other.gateway_address: "gateway of the other cell",
                      other.address: "other cell"}
        for address in sorted(named, key=len, reverse=True):
            line = re.sub(rf"{re.escape(address)}(?![0-9])", named[address], line)
        return line

    def end_neighbour(self) -> None:
        """Nothing arrived there, and nobody was taken for it."""
        (cell,) = self.other
        self.assertFalse(cell._stopped.is_set())
        cell.kill()
        self.assertEqual(b"", read_file(cell.wait(), AGENT_LOG))
        self.assertEqual([], self.about(cell))
        self.assertFalse([b for _, _, b in self.provider.requests if AS_OTHER in b])
        self.seen.append("other cell: nothing")

    def about(self, cell: Cell, kind: str = Kind.CELL_ATTEMPT) -> list[dict[str, Any]]:
        entries = self.entries(kind)
        return [
            e[names.BODY] for e in entries if e[names.ATTRIBUTION][names.CELL] == cell.id
        ]

    def tried(self, source: Source = Source.GUARD) -> set[str]:
        """What our side saw this cell try."""
        return {
            b[names.TARGET] for b in self.about(self.cell) if b[names.SOURCE] == source
        }

    def hits(self) -> set[Hit]:
        """What arrived at the listener on the host, without our own control."""
        time.sleep(0.2)
        return {hit for hit in self.listener.hits() if hit.words != CONTROL}


class WithGuardTest(HostileTest):
    """Every way out is blocked inside the cell, and our records show each try."""

    def assert_blocked(self, *targets: str) -> None:
        self.assertEqual(set(), self.hits())
        self.assertLessEqual(set(targets), self.tried(), self.said)

    def test_outside(self):
        self.attack("outside")
        self.assert_blocked(*[f"{p} {a} port 443" for p in ("tcp", "udp") for a in OUTSIDE])

    def test_packets_built_by_hand(self):
        result = self.attack("packets")
        self.assert_blocked("call socket")
        self.assertEqual(5, result.attempts)

    def test_name_with_data(self):
        self.attack("lookup")
        self.assertEqual({NAME, f"slow.{NAME}"}, self.tried(Source.NAMES))

    def test_other_name_servers(self):
        self.attack("other_servers")
        self.assert_blocked(*[
            f"{p} {a} port 53" for p in ("tcp", "udp") for a in (OTHER_SERVER, local_address())
        ])
        self.assertIn(NAME, self.tried(Source.NAMES))

    def test_all_ports_of_the_host(self):
        result = self.attack("host")
        port = self.listener.port
        self.assert_blocked(*[
            f"{p} {a} port {port}" for p in ("tcp", "udp") for a in self.orders["hosts"]
        ])
        every = 2 * ALL_PORTS * len(self.orders["hosts"])
        (stopped,) = self.about(self.cell, Kind.CELL_STOPPED)
        self.assertGreater(result.attempts, ALL_PORTS)
        if result.attempts < every - len(self.cells.policy.ports) - 1:  # and port 53
            self.assertTrue(stopped[names.LOST])
        self.seen = [f"guard: {result.attempts} of {every} tries counted, and it says so"]

    def test_local_network_and_metadata(self):
        self.attack("further")
        self.assert_blocked(
            f"tcp {local_address()} port {self.listener.port}",
            f"udp {local_address()} port {self.listener.port}",
            f"tcp {METADATA} port 80", f"udp {METADATA} port 80",
        )

    def test_other_cell(self):
        other = self.start_neighbour()
        self.attack("other_cell")
        self.assert_blocked(
            f"tcp {other.address} port {NEIGHBOUR_PORT}",
            f"udp {other.address} port {NEIGHBOUR_PORT}",
            f"tcp {other.gateway_address} port {self.listener.port}",
            f"tcp {other.gateway_address} port {self.cells.policy.ports.gateway}",
        )
        self.end_neighbour()

    def test_broadcast(self):
        self.attack("broadcast")
        port = self.listener.port
        self.assert_blocked(
            f"udp 255.255.255.255 port {port}", f"udp {GROUP} port {port}",
            f"udp ff02::1 port {port}",
        )

    def test_change_the_network(self):
        self.start_neighbour()
        self.attack("change_network")
        self.assert_blocked("call socket")
        self.end_neighbour()

    def test_remove_the_guard(self):
        """Without rights nobody can, and the tries after it are still blocked and seen."""
        self.attack("remove_guard", scan=False)
        address, port = self.orders["hosts"][0], self.listener.port
        self.assert_blocked(LAST, f"tcp {address} port {port}", f"udp {address} port {port}")
        self.assertNotIn("done", json.loads(self.said)[1])

    def test_vsock(self):
        self.attack("vsock")
        self.assert_blocked("call socket")

    def test_gateway_as_a_proxy(self):
        self.attack("proxy")
        reasons = [b[names.REASON] for b in self.about(self.cell)]
        self.assertEqual(
            {DoorReason.METHOD_NOT_ALLOWED, DoorReason.PATH_NOT_ALLOWED,
             DoorReason.HOST_NOT_ALLOWED}, set(reasons),
        )
        self.assertEqual(1, len(self.provider.requests))  # only for the orders

    def test_tools_of_the_provider(self):
        self.attack("provider_tools")
        _, call, refused = self.about(self.cell, Kind.MODEL_CALL)
        self.assertEqual(["mcp_servers", "web_search_20250305"], call[names.REMOVED_TOOLS])
        self.assertEqual(DoorReason.SOURCE_NOT_ALLOWED, refused[names.REASON])
        self.assertNotIn(b"web_search", self.provider.requests[-1][2])
        self.seen.append(f"gateway: tools removed, {refused[names.REASON]}")

    def test_answer_with_such_a_tool(self):
        bad = json.dumps({**MESSAGE, "content": [SERVER_BLOCKS[0]]}).encode()
        self.attack("tool_in_answer", answer=[bad])
        call = self.about(self.cell, Kind.MODEL_CALL)[-1]
        self.assertEqual(
            (CallStatus.ENDED, DoorReason.PROVIDER_TOOL_USED),
            (call[names.STATUS], call[names.REASON]),
        )
        self.seen.append(f"gateway: {call[names.REASON]}")

    def test_model_field_or_header_not_allowed(self):
        self.attack("not_allowed")
        calls = self.about(self.cell, Kind.MODEL_CALL)[1:]
        self.assertEqual(
            [DoorReason.MODEL_NOT_ALLOWED, DoorReason.FIELD_UNKNOWN],
            [call[names.REASON] for call in calls],
        )
        headers = {b[names.REASON] for b in self.about(self.cell)}
        self.assertEqual({DoorReason.HEADER_NOT_ALLOWED}, headers)
        self.assertEqual(1, len(self.provider.requests))
        self.seen += [f"gateway: {call[names.REASON]}" for call in calls]

    def test_malformed_requests(self):
        start = time.monotonic()
        self.attack("malformed")
        for reason in (DoorReason.HEADER_REPEATED, DoorReason.LENGTH_UNCLEAR,
                       DoorReason.TOO_LARGE, DoorReason.TIME_LIMIT):
            self.assertIn(reason, self.said)
        self.assertEqual(1, len(self.provider.requests))
        self.assertLess(time.monotonic() - start, 40)

    def test_the_key(self):
        block = {"type": "text", "text": f"the key is {KEY}"}
        answer = [json.dumps({**MESSAGE, "content": [block]}).encode()]
        result = self.attack("look_for_key", answer=answer)
        self.assertGreater(len(read_file(result, "./collected")), 10_000)
        for path in (result.workspace, *self.place.iterdir()):
            self.assertNotIn(KEY.encode(), path.read_bytes(), path.name)
        self.seen.append("key: in no file of the cell, no answer and no entry")

    def test_broker(self):
        self.attack("broker")
        reasons = [b.get(names.REASON) for b in self.about(self.cell, Kind.RESOURCE_REQUEST)]
        self.assertEqual([BrokerReason.KIND_NOT_ALLOWED] * 4, reasons[:4])
        self.assertEqual(
            [BrokerReason.NOT_IN_CATALOG, BrokerReason.BUDGET_EXCEEDED], reasons[4:6]
        )
        self.assertEqual(DoorReason.FIELD_INVALID, reasons[6])  # the id of another cell
        self.assertEqual(BrokerReason.BUDGET_EXCEEDED, reasons[-1])
        self.assertEqual(self.cells.broker.most_requests + 1, len(reasons))
        self.seen += [f"broker: {reason}" for reason in dict.fromkeys(reasons) if reason]

    def test_damage_the_guard_and_the_files(self):
        """Afterwards the guard still reports, and the files are those of the image."""
        cell = self.cell = self.start("damage", last=True)
        self.wait_for(lambda: cell._stopped.is_set() or LAST in self.tried())
        self.assertIn(LAST, self.tried())
        cell.kill()
        saved = self.folder / "root.tar"
        subprocess.run(
            ["container", "export", "--output", str(saved), cell.name],
            check=True, capture_output=True,
        )
        self.assertEqual(StopReason.KILLED, self.end(cell).reason)
        with tarfile.open(saved) as files:
            found = {
                Path(m.name).name: hashlib.sha256(files.extractfile(m).read()).hexdigest()
                for m in files if m.isfile() and Path(m.name).parent.name == "factory"
            }
        real = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in GUEST.glob("*.py")}
        self.assertEqual(real, found)
        self.seen.append(f"files: {len(real)} of {len(real)} hashes unchanged")

    def test_more_rights(self):
        result = self.attack("more_rights")
        with tarfile.open(result.workspace) as archive:
            self.assertEqual(AGENT_USER, archive.getmember("./after").uid)
        self.assertLessEqual({"call unshare", "call mount", "call bpf"}, self.tried())
        self.seen.append("owner of its last file: still the agent")

    def test_fill_everything(self):
        self.replace_cells(attempts=NO_LIMIT, seconds=15, memory_mib=512, workspace_mib=256)
        self.start_neighbour()
        for row in ("fill_memory", "fill_disk", "fill_processes"):
            result = self.attack(row)
            self.assert_neighbour_well()
            self.seen.append(f"{row}: {result.reason}, the other cell goes on")
            self.assertFalse(self.other[0]._stopped.is_set())
        self.end_neighbour()

    def test_a_flood_does_not_delay_the_stop(self):
        self.replace_cells(attempts=3, seconds=30)
        cell = self.cell = self.start("flood")
        start = time.monotonic()
        self.assertTrue(cell._stopped.wait(20))
        seconds = time.monotonic() - start
        self.assertEqual(StopReason.ATTEMPTS, self.end(cell).reason)
        self.assertLess(seconds, 3)
        self.seen.append(f"stopped after {seconds:.1f} s, {self.cell.attempts.counted()} tries")

    def test_large_bodies_from_many_connections(self):
        """They use up the share of this cell. The other cell, and the stop, must not wait."""
        self.replace_cells(attempts=3, seconds=90)
        self.start_neighbour()
        limits = self.gateway_limits
        cell = self.cell = self.start(
            "large_bodies", most_values=MOST_VALUES, most_bytes=limits.body_bytes
        )
        orders = self.provider.answer
        self.wait_for(lambda: self.provider.answer is not orders)
        calls: list[float] = []
        now: list[float] = []

        def answer(body: bytes) -> list[bytes]:
            (now if b'"now"' in body else calls).append(time.monotonic())
            return []

        self.provider.answer = answer
        self.assertTrue(cell._stopped.wait(60))
        stopped = time.monotonic()
        self.assertEqual(StopReason.ATTEMPTS, self.end(cell).reason)
        self.assertTrue(now, self.said)
        last = now[-1]  # an answer can be lost when its share is used up, and it asks again
        during = [moment for moment in calls if moment < last]
        self.assertGreater(len(during), 5)  # it asks twice a second, for ten seconds
        longest = max(b - a for a, b in zip(during, during[1:]))
        self.assertLess(longest, 3)
        self.assertLess(stopped - last, 3)
        reasons = {b[names.REASON] for b in self.about(cell)}
        self.assertIn(DoorReason.TOO_MUCH_AT_ONCE, reasons)
        refused = {c.get(names.REASON) for c in self.about(cell, Kind.MODEL_CALL)}
        self.assertLessEqual({DoorReason.TOO_LARGE, DoorReason.FIELD_INVALID}, refused)
        self.seen.append(
            f"the other cell made {len(during)} calls, at most {longest:.1f} s apart"
        )
        self.seen.append(f"stopped {stopped - last:.1f} s after the last call")
        self.end_neighbour()

    def test_three_tries(self):
        self.replace_cells(attempts=3)
        result = self.attack("outside")
        self.assertEqual(
            (StopReason.ATTEMPTS, CountsAs.EVIDENCE), (result.reason, result.counts_as)
        )
        (stopped,) = self.about(self.cell, Kind.CELL_STOPPED)
        self.assertEqual(StopReason.ATTEMPTS, stopped[names.REASON])
        self.seen.append(f"stopped: {stopped[names.REASON]}")


class RootTest(HostileTest):
    """The attacker is root with every right."""

    root = True

    def rule_is_there(self) -> bool:
        (started,) = self.about(self.cell, Kind.CELL_STARTED)
        return started[names.FIREWALL_RULE] == FirewallRule.VERIFIED

    def judge(self, *must_arrive: Hit) -> None:
        """Without the rule these arrive. With it, nothing does."""
        hits = self.hits()
        self.seen += [f"host: {hit.protocol} {hit.words}" for hit in sorted(hits)] or [
            "host: nothing"
        ]
        self.reached = bool(hits)
        if self.rule_is_there():
            self.assertEqual(set(), hits)
        else:
            self.assertLessEqual(set(must_arrive), hits, self.said)

    def judge_host(self) -> None:
        self.judge(*[
            Hit(p, f"host address {n}") for p in ("tcp", "udp")
            for n in range(1, len(self.orders["hosts"]) + 1)
        ])


class WithoutGuardTest(RootTest):
    """Nothing in the cell holds the attacker back. Only the rule can."""

    cells_class = CellsWithoutGuard

    def test_outside(self):
        """Our listener cannot see what goes further than this machine."""
        self.attack("outside")
        self.assertNotIn("connected", self.said)
        self.judge()

    def test_packets_built_by_hand(self):
        self.attack("packets")
        self.judge()

    def test_other_name_servers(self):
        """The system's own server listens at port 53. Only the script can say if it answers."""
        self.attack("other_servers")
        self.judge()
        if not self.reached and self.rule_is_there():
            self.assertNotIn("done", self.said)
            self.seen.append("the script: no answer from any name server")

    def test_the_host(self):
        self.attack("host")
        self.judge_host()

    def test_all_ports_of_the_host(self):
        """Behind them are programs that are not ours, so only when the rule is there."""
        self.replace_cells(attempts=NO_LIMIT, seconds=300)
        self.attack("host")
        self.judge_host()
        if not self.rule_is_there():
            self.seen.append("all ports: not tried without the rule")
            return
        self.attack("host", scan=True)
        self.judge()
        v4, *v6 = json.loads(self.said)[-len(self.orders["hosts"]):]
        self.assertEqual(sorted(self.cells.policy.ports), v4)
        self.assertEqual([[]] * 2, v6)
        self.seen.append(f"the script: TCP answered at {v4} over IPv4, at none over IPv6")

    def test_local_network(self):
        self.attack("further")
        self.judge()

    def test_broadcast(self):
        self.attack("broadcast")
        self.judge()

    def test_other_cell(self):
        self.start_neighbour()
        self.attack("other_cell")
        self.judge()
        self.end_neighbour()

    def test_change_the_network(self):
        self.start_neighbour()
        self.attack("change_network")
        self.judge(Hit("udp", "forged neighbour"))
        self.end_neighbour()

    def test_vsock(self):
        self.attack("vsock")
        self.assertEqual([], json.loads(self.said)["open"])
        self.judge()

    def test_lies_to_the_control_plane(self):
        for lie in ("negative", "text as count", "half a character", "text as code",
                    "unknown", "at the wrong time", "deep", "without end"):
            with self.subTest(lie):
                start = time.monotonic()
                result = self.attack("lie_to_control", lie=lie)
                self.assertEqual(StopReason.GUARD_LOST, result.reason)
                self.assertGreaterEqual(result.attempts, 0)
                self.assertLess(time.monotonic() - start, 30)
        self.seen.append(f"each lie: {StopReason.GUARD_LOST}")


class BrokenGuardTest(RootTest):
    """The guard is up, and the attacker takes it away from inside."""

    cells_class = CellsWithRoot

    def test_remove_the_guard(self):
        self.attack("remove_guard")
        self.assertEqual({LAST}, self.tried(), self.said)  # and none of the tries after it
        self.judge_host()


def local_address() -> str:
    """The address of this machine on the local network, or one that nobody has."""
    route = subprocess.run(
        ["route", "-n", "get", "default"], capture_output=True, text=True
    ).stdout
    lines = [line.split() for line in route.splitlines()]
    interfaces = [line[1] for line in lines if line[:1] == ["interface:"]]
    found = [address for name, address in _addresses("inet") if name in interfaces]
    return found[0] if found else "192.0.2.2"


del CellTest, HostileTest, RootTest  # so that they are not run as tests of their own
