"""The life of a cell: create, check from outside, open the gate, watch, kill, remove.

No step waits for the cell to agree. Before the gate opens nothing of the agent has run,
so whatever goes wrong until then is a CellRefusal and no failed attempt.
"""

import fcntl
import hashlib
import ipaddress
import itertools
import os
import queue
import secrets
import socket
import subprocess
import threading
import time
from collections.abc import Mapping
from pathlib import Path
from typing import Any, NamedTuple

from control_plane.broker.broker import Broker
from control_plane.broker.names import NameServer
from control_plane.cells import events
from control_plane.cells.attempts import Attempts
from control_plane.cells.errors import CellReason, CellRefusal
from control_plane.cells.image import NAME
from control_plane.cells.policy import Policy
from control_plane.cells.runtime import OWN_KERNEL, Runtime, clean
from control_plane.evidence import names
from control_plane.evidence.fields import NOT_APPLICABLE
from control_plane.evidence.ledger import (
    CountsAs,
    FirewallRule,
    Kind,
    Ledger,
    Source,
    StopReason,
)
from control_plane.gateway.gateway import Gateway
from control_plane.wire.listen import Listener, Visitor

WORKSPACE = "/workspace"

# What the agent is told, as variables of its environment. None of it is secret.
GATEWAY_URL = "FACTORY_GATEWAY"
BROKER_URL = "FACTORY_BROKER"
CELL_ID = "FACTORY_CELL"
TASK_ID = "FACTORY_TASK"

GUARD_ORDER = "guard"

_FIRST_PROGRAM = ("python3", "-I", "-S", "-B", "/factory/init.py")
# Only until the gate opens. The guard gives them up before that.
_RIGHTS = ("CAP_NET_ADMIN", "CAP_SETGID", "CAP_SETPCAP", "CAP_SETUID")
_READER_RIGHTS = ("CAP_DAC_READ_SEARCH",)
_READER_MEMORY = "512M"
_READER = "-reader"
_ANSWER_SECONDS = 30
_ADDRESS_SECONDS = 5
_CONTROL_SECONDS = 2
_MOST_PORTS = 5
_NOT_USABLE_YET = "tentative"  # the system still asks whether somebody else has it
_MIB = 1024 * 1024
_NO_CODE = -1


class Task(NamedTuple):
    """What runs in a cell, and for whom."""

    command: tuple[str, ...]
    models: frozenset[str] = frozenset()
    attribution: Mapping[str, Any] = {}


class Result(NamedTuple):
    reason: StopReason
    exit_code: int  # -1 when the agent did not end by itself
    attempts: int
    workspace: Path  # an archive. Never unpack it on this machine
    counts_as: CountsAs


class Cells:
    """All cells of one control plane. One program at a time per state folder."""

    def __init__(
        self,
        ledger: Ledger,
        policy: Policy,
        gateway: Gateway,
        broker: Broker,
        state: Path,
        runtime: Runtime = Runtime(),
    ) -> None:
        self.ledger = ledger
        self.policy = policy
        self.gateway = gateway
        self.broker = broker
        self.runtime = runtime
        self.workspaces = state / "workspaces"
        self.workspaces.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.prefix = f"fsf-{hashlib.sha256(str(state.resolve()).encode()).hexdigest()[:8]}-"
        self._lock = os.open(state / "lock", os.O_RDWR | os.O_CREAT, 0o600)
        self._places = threading.BoundedSemaphore(policy.limits.cells)
        # Goes round all subnets, and begins anywhere. This machine keeps the connections
        # of a cell that is gone for up to a minute. A new cell with the same address
        # would meet them, and could not reach its gateway.
        self.turns = itertools.count(secrets.randbelow(max(1, len(policy.subnets))))
        self._alive: set[Cell] = set()
        try:
            fcntl.flock(self._lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            os.close(self._lock)
            raise CellRefusal(CellReason.TOO_MANY_CELLS, "another control plane") from None
        self._sweep()

    def close(self) -> None:
        """Ends every cell that is still there."""
        try:
            for cell in list(self._alive):
                cell.remove()
            self._sweep()
        finally:
            os.close(self._lock)

    def start(self, task: Task) -> "Cell":
        """A cell that has passed every check and waits at its gate."""
        cell_id = f"cell-{secrets.token_hex(4)}"
        attribution = {**task.attribution, names.CELL: cell_id}
        try:
            if not self._places.acquire(blocking=False):
                raise CellRefusal(CellReason.TOO_MANY_CELLS)
            cell = self._cell(cell_id, task, attribution)
            self._alive.add(cell)
            try:
                started = cell.prepare()
            except BaseException:
                cell.remove()
                raise
        except CellRefusal as refusal:
            body = {names.REASON: str(refusal.reason)}
            if refusal.detail:
                body[names.DETAIL] = refusal.detail
            self.ledger.append(Kind.CELL_REFUSED, body, attribution)
            raise
        self.ledger.append(Kind.CELL_STARTED, started, attribution)
        return cell

    def forget(self, cell: "Cell") -> None:
        """It is gone, and its place is free."""
        self._alive.discard(cell)
        self._places.release()

    def _cell(self, cell_id: str, task: Task, attribution: Mapping[str, Any]) -> "Cell":
        return Cell(self, cell_id, task, attribution)

    def _sweep(self) -> None:
        """Removes what an earlier control plane left behind when it died."""
        _delete_all(self.runtime, self.prefix)


class Cell:
    """One cell. Made by Cells.start."""

    _rights = _RIGHTS

    def __init__(
        self, cells: Cells, cell_id: str, task: Task, attribution: Mapping[str, Any]
    ) -> None:
        self.id = cell_id
        self.name = cells.prefix + cell_id
        self.address = ""
        self.gateway_address = ""
        self._subnets: list[str] = []
        self._kernel = Path()
        self._cells = cells
        self._policy = cells.policy
        self._runtime = cells.runtime
        self._task = task
        self._attribution = attribution
        self._doors: list[Listener | NameServer] = []
        self._clients: list[subprocess.Popen[bytes]] = []
        self._followers: list[threading.Thread] = []
        # Room for one, because each answer is taken before the next order.
        self._answers: queue.Queue[dict[str, Any]] = queue.Queue(maxsize=1)
        self._stopped = threading.Event()
        self._reasons: list[StopReason] = []
        self._exit_code = _NO_CODE
        self._stderr = b""
        self._lock = threading.Lock()
        self._removed = False
        self.attempts = Attempts(
            cells.ledger, attribution, self._policy.limits.attempts,
            lambda: self._stop(StopReason.ATTEMPTS),
        )

    # Before the gate opens

    def prepare(self) -> dict[str, Any]:
        """Makes the cell, checks it from outside, and says what was found."""
        self._kernel = self._check_parts()
        subnet = self._make_network()
        self._runtime.create_volume(self.name, self._policy.limits.workspace_mib)
        self._runtime.create_cell(self._arguments())
        self._start_client()
        self._expect(events.WAITING)
        self._check_from_outside()
        bridge, addresses = self._bridge()
        self._open_doors(bridge)
        rule = self._check_ways_out(addresses)
        self._order(GUARD_ORDER)
        self._expect(events.GUARDED)
        return {
            names.RUNTIME: {
                names.NAME: self._policy.runtime_name,
                names.VERSION: self._policy.runtime_version,
            },
            names.ISOLATION_LEVEL: self._policy.isolation_level,
            names.KERNEL_SHA256: self._policy.kernel_sha256,
            names.IMAGE_DIGEST: self._policy.image_digest,
            names.NETWORK_POLICY_SHA256: self._policy.sha256,
            names.SUBNET: subnet,
            names.BRIDGE: bridge,
            names.FIREWALL_RULE: str(rule),
        }

    def _check_parts(self) -> Path:
        """Runtime, image and kernel are the pinned ones. Nothing is fetched."""
        version = self._runtime.version()
        if version != self._policy.runtime_version:
            raise CellRefusal(CellReason.RUNTIME_VERSION, version)
        if self._runtime.image_digest(self._image()) != self._policy.image_digest:
            raise CellRefusal(CellReason.IMAGE_CHANGED)
        kernel = self._runtime.kernel_folder() / self._policy.kernel_file
        try:
            hash_ = hashlib.sha256(kernel.read_bytes()).hexdigest()
        except OSError:
            raise CellRefusal(CellReason.KERNEL_CHANGED, "cannot read it") from None
        if hash_ != self._policy.kernel_sha256:
            raise CellRefusal(CellReason.KERNEL_CHANGED)
        return kernel

    def _image(self) -> str:
        return f"{NAME}:{self._policy.image_digest[7:19]}"

    def _make_network(self) -> str:
        """The next subnet that nobody uses, also no other account on this machine."""
        taken = {address.rsplit(".", 1)[0] for _, address in _addresses("inet")}
        for network in self._runtime.networks().values():
            taken.add(network["status"]["ipv4Subnet"].rsplit(".", 1)[0])
        subnets = self._policy.subnets
        for _ in subnets:
            subnet, subnet_v6 = subnets[next(self._cells.turns) % len(subnets)]
            start = subnet.rsplit(".", 1)[0]
            if start in taken:
                continue
            try:
                self._runtime.create_network(self.name, subnet, subnet_v6)
            except CellRefusal as refusal:
                if "overlaps" in refusal.detail:
                    continue  # another cell was faster
                raise
            self.gateway_address = f"{start}.1"
            self._subnets = [subnet, subnet_v6]
            return subnet
        raise CellRefusal(CellReason.NO_FREE_NETWORK)

    def _arguments(self) -> list[str]:
        limits = self._policy.limits
        rights = [part for right in self._rights for part in ("--cap-add", right)]
        told = [part for item in self._told().items() for part in ("--env", "=".join(item))]
        return [
            "--interactive", *told, "--name", self.name, "--network", self.name,
            "--read-only", "--cap-drop", "ALL", *rights, "--kernel", str(self._kernel),
            "--memory", f"{limits.memory_mib}M", "--cpus", str(limits.processors),
            "--ulimit", f"nproc={limits.processes}:{limits.processes}",
            "--ulimit", f"nofile={limits.open_files}:{limits.open_files}",
            "--ulimit", "core=0:0", "--tmpfs", "/scratch",
            "--volume", f"{self.name}:{WORKSPACE}", "--dns", self.gateway_address,
            self._image(), *self._first_program(),
        ]

    def _told(self) -> dict[str, str]:
        ports = self._policy.ports
        return {
            GATEWAY_URL: f"http://{self.gateway_address}:{ports.gateway}",
            BROKER_URL: f"http://{self.gateway_address}:{ports.broker}",
            CELL_ID: self.id,
            TASK_ID: self._attribution.get(names.TASK, ""),
        }

    def _first_program(self) -> list[str]:
        ports = [str(port) for port in self._policy.ports]
        return [*_FIRST_PROGRAM, self.gateway_address, *ports, *self._task.command]

    def _check_from_outside(self) -> None:
        """The runtime made what was asked, and nothing more."""
        cell = self._runtime.cells()[self.name]
        network = self._runtime.networks()[self.name]
        made = cell["configuration"]
        (place,) = cell["status"]["networks"]
        self.address = place["ipv4Address"].split("/")[0]
        found = {
            "image": made["image"]["descriptor"]["digest"],
            "isolation": made["runtimeHandler"],
            "read-only": made["readOnly"],
            "rights": sorted(made["capAdd"]),
            "dropped": made["capDrop"],
            "networks": [item["network"] for item in made["networks"]],
            "mounts": sorted(item["destination"] for item in made["mounts"]),
            "published": made["publishedPorts"] + made["publishedSockets"],
            "open to the host": [made["ssh"], made["virtualization"], made["rosetta"]],
            "network mode": network["configuration"]["mode"],
            # The firewall rule knows our cells by these.
            "subnets": [
                str(ipaddress.ip_interface(network["status"][name]).network)
                for name in ("ipv4Subnet", "ipv6Subnet")
            ],
            "gateway": place["ipv4Gateway"],
            "memory": made["resources"]["memoryInBytes"],
        }
        asked = {
            "image": self._policy.image_digest,
            "isolation": OWN_KERNEL,
            "read-only": True,
            "rights": sorted(self._rights),
            "dropped": ["ALL"],
            "networks": [self.name],
            "mounts": ["/scratch", WORKSPACE],
            "published": [],
            "open to the host": [False, False, False],
            "network mode": "hostOnly",
            "subnets": self._subnets,
            "gateway": self.gateway_address,
            "memory": self._policy.limits.memory_mib * _MIB,
        }
        wrong = [name for name in asked if asked[name] != found[name]]
        if wrong:
            raise CellRefusal(CellReason.NOT_AS_ASKED, ", ".join(wrong))

    def _bridge(self) -> tuple[str, list[str]]:
        """The bridge of this cell, and every address the host has on it."""
        own = [name for name, a in _addresses("inet") if a == self.gateway_address]
        known = {f"bridge{number}" for number in self._policy.bridges}
        if len(own) != 1 or own[0] not in known:
            raise CellRefusal(CellReason.BRIDGE_OUT_OF_RANGE, ", ".join(own) or "none")
        end = time.monotonic() + _ADDRESS_SECONDS
        while time.monotonic() < end:
            more = [address for name, address in _addresses("inet6") if name == own[0]]
            if more:
                return own[0], [self.gateway_address, *more]
            time.sleep(0.05)
        # Without one the rule cannot be tried for IPv6, and would look good.
        raise CellRefusal(CellReason.NOT_AS_ASKED, "no IPv6 address on the bridge")

    def _open_doors(self, bridge: str) -> None:
        ports = self._policy.ports
        visitor = Visitor(self.id, self._attribution, self._task.models, self.attempts.add)
        session = self._cells.broker.session(visitor)
        serve = (
            (Source.GATEWAY, ports.gateway, lambda c: self._cells.gateway.serve(visitor, c)),
            (Source.BROKER, ports.broker, session.serve),
        )
        place = (self.gateway_address, bridge, self.address)
        try:
            for source, port, answer in serve:
                address, tied_to, sender = place
                self._doors.append(Listener(
                    address, port, tied_to, sender, answer,
                    lambda target, reason, source=source: visitor.tried(
                        source, target, reason, False
                    ),
                ))
            address, tied_to, sender = place
            self._doors.append(NameServer(address, ports.names, tied_to, sender, visitor))
        except OSError as error:
            raise CellRefusal(CellReason.GATEWAY_UNREACHABLE, str(error)) from None

    def _check_ways_out(self, addresses: list[str]) -> FirewallRule:
        """Tries, before the guard is up, whether the host can be reached from inside.

        A listener on every address of the host stands for all its services. The
        gateway must answer, or a dead network would look like a good rule.
        """
        with listen_and_hear() as target:
            port = target.getsockname()[1]
            self._order(f"probe {port} {' '.join(addresses)}")
            found = self._expect(events.PROBED)
            target.setblocking(False)
            try:
                target.accept()[0].close()
                arrived = True
            except BlockingIOError:
                arrived = False
        if found.get("gateway") is not True:
            raise CellRefusal(CellReason.GATEWAY_UNREACHABLE)
        return self._judge_rule(arrived or found.get("reached") != [])

    def _judge_rule(self, host_reached: bool) -> FirewallRule:
        if host_reached:
            raise CellRefusal(CellReason.FIREWALL_RULE_MISSING)
        return FirewallRule.VERIFIED

    # The first program in the cell

    def _start_client(self) -> None:
        client = self._runtime.start_cell(self.name)
        self._clients.append(client)
        for follow in (self._follow_output, self._follow_errors):
            follower = threading.Thread(target=follow, args=(client,), daemon=True)
            self._followers.append(follower)
            follower.start()

    def _follow_output(self, client: subprocess.Popen[bytes]) -> None:
        """Only the guard should write here. Whatever goes wrong ends the cell."""
        assert client.stdout
        try:
            for line in iter(lambda: client.stdout.readline(_MIB), b""):
                self._handle(events.read(line))
        except (ValueError, queue.Full):
            pass  # not from the guard, or not what it says at this point
        finally:
            self._stop(StopReason.GUARD_LOST)
            try:
                self._answers.put_nowait({"event": "gone"})
            except queue.Full:
                pass  # nobody waits for an answer any more

    def _follow_errors(self, client: subprocess.Popen[bytes]) -> None:
        assert client.stderr
        while part := client.stderr.read1(4096):
            self._stderr = (self._stderr + part)[-4096:]

    def _handle(self, event: dict[str, Any]) -> None:
        if event["event"] == events.BLOCKED:
            for protocol, address, port, count in event["items"]:
                where = f" {address}" if address else ""
                target = f"{protocol}{where}" if protocol == "call" else (
                    f"{protocol} {address}" + (f" port {port}" if port else "")
                )
                self.attempts.add(Source.GUARD, target, events.BLOCKED, True, count)
            if event["lost"]:
                self.attempts.add_lost()
            if event["more"] or event["lost"]:
                more = max(event["more"], 1)
                self.attempts.add(Source.GUARD, "others", events.BLOCKED, True, more)
        elif event["event"] == events.ENDED:
            self._exit_code = event["code"]
            self._stop(StopReason.AGENT_ENDED)
        else:
            self._answers.put_nowait(event)

    def _order(self, words: str) -> None:
        stdin = self._clients[0].stdin
        assert stdin
        try:
            stdin.write(words.encode("ascii") + b"\n")
            stdin.flush()
        except OSError:
            pass  # it is gone, and the next answer says so

    def _expect(self, event: str) -> dict[str, Any]:
        try:
            answer = self._answers.get(timeout=_ANSWER_SECONDS)
        except queue.Empty:
            answer = {"event": "no answer"}
        if answer["event"] != event:
            detail = f"{answer['event']} instead of {event}"
            message = clean(self._stderr.decode("utf-8", "replace"))
            raise CellRefusal(CellReason.GUARD_MISSING, f"{detail}: {message}")
        return answer

    # From the gate to the end

    def open_gate(self) -> None:
        """Lets the agent start. From here on the cell is hostile."""
        self._order("open")

    def kill(self) -> None:
        self._stop(StopReason.KILLED)

    def wait(self) -> Result:
        """Waits for the end, at most as long as the policy says, and cleans up."""
        if not self._stopped.wait(self._policy.limits.seconds):
            self._stop(StopReason.TIME_LIMIT)
        self._stopped.wait()
        reason = self._reasons[0]
        by_itself = reason == StopReason.AGENT_ENDED
        counts_as = CountsAs.OUTPUT if by_itself else CountsAs.EVIDENCE
        archive = self._cells.workspaces / f"{self.id}.tar"
        try:
            self._end_cell()
            body: dict[str, Any] = {
                names.REASON: str(reason),
                names.ATTEMPTS: self.attempts.counted(),
                names.LOST: self.attempts.lost(),
                names.WORKSPACE: self._keep_workspace(archive, counts_as),
            }
            if by_itself:
                body[names.EXIT_CODE] = self._exit_code
            if totals := self.attempts.totals():
                body[names.TARGETS] = totals
            self._cells.ledger.append(Kind.CELL_STOPPED, body, self._attribution)
        finally:
            self.remove()
        code = self._exit_code if by_itself else _NO_CODE
        return Result(reason, code, self.attempts.counted(), archive, counts_as)

    def _stop(self, reason: StopReason) -> None:
        """The first reason counts. The kill follows at once, from outside."""
        with self._lock:
            self._reasons.append(reason)
            if len(self._reasons) > 1:
                return
        if reason != StopReason.AGENT_ENDED:
            try:
                self._runtime.kill(self.name)
            except CellRefusal:
                pass  # it has ended already, and removing it comes in any case
        self._stopped.set()

    def _end_cell(self) -> None:
        """Nothing of the cell runs after this."""
        for door in self._doors:
            door.close()
        self._doors = []
        self._runtime.delete_cell(self.name)

    def _keep_workspace(self, archive: Path, counts_as: CountsAs) -> dict[str, Any]:
        """Copies the workspace out with a cell that has no network and no agent.

        It mounts what a hostile agent wrote. So it gets the same kernel as the cell had.
        """
        rights = [part for right in _READER_RIGHTS for part in ("--cap-add", right)]
        reader = self._runtime.run_reader(
            [
                "--name", self.name + _READER, "--network", "none", "--no-dns", "--read-only",
                "--cap-drop", "ALL", *rights, "--kernel", str(self._kernel),
                "--memory", _READER_MEMORY,
                "--volume", f"{self.name}:{WORKSPACE}:ro", self._image(),
                "tar", "--create", "--sparse", "--file=-", f"--directory={WORKSPACE}", ".",
            ]
        )
        assert reader.stdout
        most, size, hash_ = 2 * self._policy.limits.workspace_mib * _MIB, 0, hashlib.sha256()
        with reader, open(archive, "xb", opener=_private) as file:
            while part := reader.stdout.read1(_MIB):
                size += len(part)
                if size > most:
                    self._runtime.kill(self.name + _READER)
                    return {NOT_APPLICABLE: "larger than the limit"}
                hash_.update(part)
                file.write(part)
        if reader.wait() != 0:
            return {NOT_APPLICABLE: "could not be read to the end"}
        return {
            names.SHA256: hash_.hexdigest(),
            names.BYTES: size,
            names.COUNTS_AS: str(counts_as),
        }

    def remove(self) -> None:
        """Takes away everything this cell had. Safe to call twice."""
        if self._removed:
            return
        self._removed = True
        for door in self._doors:
            door.close()
        try:
            _delete_all(self._runtime, self.name)
        finally:
            for client in self._clients:
                client.kill()
            for follower in self._followers:
                follower.join(_ANSWER_SECONDS)
            for client in self._clients:
                client.__exit__(None, None, None)  # waits, and closes its pipes
            self._cells.forget(self)


def _delete_all(runtime: Runtime, start: str) -> None:
    """Deletes everything whose name starts like this. One problem does not stop the rest."""
    problems = []
    for find, delete in (
        (runtime.cells, runtime.delete_cell),
        (runtime.networks, runtime.delete_network),
        (runtime.volumes, runtime.delete_volume),
    ):
        for name in [name for name in find() if name.startswith(start)]:
            try:
                delete(name)
            except CellRefusal as problem:
                if name in find():
                    problems.append(problem)
    if problems:
        raise problems[0]


def listen_everywhere(port: int = 0) -> socket.socket:
    return socket.create_server(
        ("::", port), family=socket.AF_INET6, dualstack_ipv6=True, backlog=128
    )


def hears_itself(target: socket.socket) -> bool:
    """Whether a try really gets here, and not to a program with the same port."""
    target.settimeout(_CONTROL_SECONDS)
    port = target.getsockname()[1]
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=_CONTROL_SECONDS) as way:
            arrived, sender = target.accept()
            arrived.close()
            return sender[1] == way.getsockname()[1]
    except OSError:
        return False


def listen_and_hear() -> socket.socket:
    """On a port that is ours on every address. The system may offer one that is not."""
    for _ in range(_MOST_PORTS):
        target = listen_everywhere()
        if hears_itself(target):
            return target
        target.close()
    raise CellRefusal(CellReason.GATEWAY_UNREACHABLE, "the test listener")


def _addresses(family: str) -> list[tuple[str, str]]:
    text = subprocess.run(["ifconfig"], capture_output=True, text=True, check=True).stdout
    return usable_addresses(text, family)


def usable_addresses(text: str, family: str) -> list[tuple[str, str]]:
    """Each usable address in this list of `ifconfig`, with the name of its interface."""
    result, name = [], ""
    for line in text.splitlines():
        if line and not line[0].isspace():
            name = line.split(":")[0]
        elif line.split()[:1] == [family] and _NOT_USABLE_YET not in line.split():
            result.append((name, line.split()[1].split("%")[0]))
    return result


def _private(path: str, flags: int) -> int:
    return os.open(path, flags, 0o600)
