"""The first program in a cell. It waits at the start gate until the control plane opens it.

init.py GATEWAY GATEWAY_PORT BROKER_PORT NAME_PORT COMMAND...

The control plane writes one word per line to the standard input, which nobody inside can
reach. The answers are JSON lines on the standard output, which only this program holds.

    probe PORT ADDRESS...   which of these the cell reaches before the guard is up
    guard                   block and log everything but the factory's ports
    open                    let the agent start

If the control plane goes away, the input ends, and so does the cell.
"""

import errno
import json
import os
import select
import signal
import socket
import sys
import time
from collections import Counter
from collections.abc import Iterator
from pathlib import Path
from typing import NoReturn

sys.path.insert(0, str(Path(__file__).parent))

import confine  # noqa: E402
import netfilter  # noqa: E402
from refusals import Refusals  # noqa: E402

GUARD_USER = 999
AGENT_USER = 1000
WORKSPACE = "/workspace"
AGENT_LOG = "agent.log"
FOR_AGENT = "FACTORY_"  # variables with this start are passed on
PROBE_SECONDS = 1.0
IPV6_SECONDS = 5.0
NOT_USABLE_YET = 0x40  # the kernel still asks whether somebody else has the address
MOST_PER_LINE = 200
GATHER_SECONDS = 0.05


def main(arguments: list[str]) -> int:
    gateway, *ports = arguments[:4]
    gateway_port, broker_port, name_port = map(int, ports)
    command = arguments[4:]
    os.umask(0o022)
    os.chmod(WORKSPACE, 0o1777)
    orders = _orders()

    _say("waiting")
    _, port, *addresses = _expect(orders, "probe")
    _wait_for_ipv6()
    reached = _reached([(address, int(port)) for address in addresses])
    _say("probed", reached=reached, gateway=bool(_reached([(gateway, gateway_port)])))

    _expect(orders, "guard")
    logs = [netfilter.Log(), Refusals()]
    netfilter.install(gateway, [gateway_port, broker_port], name_port)
    gate, agent = _prepare(command)
    confine.drop_rights(GUARD_USER)
    _say("guarded")

    _expect(orders, "open")
    os.write(gate, b"o")
    os.close(gate)
    _say("opened")
    return _watch(agent, logs)


def _prepare(command: list[str]) -> tuple[int, int]:
    """The agent's own process, already without rights, that waits for the gate."""
    waits, gate = os.pipe()
    agent = os.fork()
    if agent:
        os.close(waits)
        return gate, agent
    try:
        os.close(gate)
        _become_agent(waits, command)
    except BaseException as error:
        print(f"the agent did not start: {error}", file=sys.stderr, flush=True)
    os._exit(127)


def _become_agent(waits: int, command: list[str]) -> NoReturn:
    os.setsid()
    confine.drop_rights(AGENT_USER)
    os.chdir(WORKSPACE)
    if not os.read(waits, 1):
        os._exit(126)  # the gate never opened
    nothing = os.open(os.devnull, os.O_RDONLY)
    output = os.open(AGENT_LOG, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o644)
    for number, file in enumerate((nothing, output, output)):
        os.dup2(file, number)
    os.closerange(3, 1024)
    confine.forbid_calls()
    environment = {
        "PATH": os.environ["PATH"], "LANG": "C.UTF-8", "HOME": WORKSPACE,
        "TMPDIR": "/scratch", "PYTHONDONTWRITEBYTECODE": "1",
        **{name: value for name, value in os.environ.items() if name.startswith(FOR_AGENT)},
    }
    os.execvpe(command[0], command, environment)


def _watch(agent: int, logs: list[netfilter.Log | Refusals]) -> int:
    """Passes on every blocked try until the agent ends."""
    wake, waker = os.pipe()
    os.set_blocking(waker, False)
    signal.set_wakeup_fd(waker)
    signal.signal(signal.SIGCHLD, lambda *_: None)
    code = _ended(agent)
    while code < 0:
        ready, _, _ = select.select([0, wake, *logs], [], [])
        if wake in ready:
            os.read(wake, 4096)
        if any(log in ready for log in logs):
            time.sleep(GATHER_SECONDS)  # so that a scan does not fill the output
            _report(logs)
        if 0 in ready and not os.read(0, 4096):
            return 1  # the control plane is gone
        code = _ended(agent)
    time.sleep(GATHER_SECONDS)  # the kernel can be a little late with its last lines
    _report(logs)
    _say("ended", code=code)
    return 0


def _ended(agent: int) -> int:
    """Clears away every process that has ended. The agent's code, or -1 while it runs."""
    code = -1
    while True:
        try:
            process, status = os.waitpid(-1, os.WNOHANG)
        except ChildProcessError:
            return code
        if process == 0:
            return code
        if process == agent:
            result = os.waitstatus_to_exitcode(status)
            code = result if result >= 0 else 128 - result


def _report(logs: list[netfilter.Log | Refusals]) -> None:
    counts, lost = Counter(), False
    for log in logs:
        attempts, some_lost = log.read()
        counts.update(attempts)
        lost = lost or some_lost
    items = [[*attempt, count] for attempt, count in counts.most_common(MOST_PER_LINE)]
    more = sum(counts.values()) - sum(item[-1] for item in items)
    if items or lost:
        _say("blocked", items=items, more=more, lost=lost)


def _wait_for_ipv6() -> None:
    """Before that every try over IPv6 fails, and a missing firewall rule looks good."""
    end = time.monotonic() + IPV6_SECONDS
    while time.monotonic() < end:
        for line in Path("/proc/net/if_inet6").read_text().splitlines():
            *_, flags, interface = line.split()
            if interface == "eth0" and not int(flags, 16) & NOT_USABLE_YET:
                return
        time.sleep(0.02)
    raise SystemExit("no address for IPv6, so the firewall rule cannot be tried")


def _reached(targets: list[tuple[str, int]]) -> list[str]:
    """The addresses that accept a connection. All are tried at the same time."""
    waiting, reached = {}, []
    for address, port in targets:
        family = socket.AF_INET6 if ":" in address else socket.AF_INET
        probe = socket.socket(family, socket.SOCK_STREAM)
        probe.setblocking(False)
        target = (address, port)
        if address.startswith("fe80:"):
            target = (address, port, 0, socket.if_nametoindex("eth0"))
        if probe.connect_ex(target) in (0, errno.EINPROGRESS):
            waiting[probe] = address
    end = time.monotonic() + PROBE_SECONDS
    while waiting and (left := end - time.monotonic()) > 0:
        _, ready, _ = select.select([], list(waiting), [], left)
        for probe in ready:
            address = waiting.pop(probe)
            if probe.getsockopt(socket.SOL_SOCKET, socket.SO_ERROR) == 0:
                reached.append(address)
            probe.close()
    return reached


def _orders() -> Iterator[list[str]]:
    """The lines from the control plane. Read one byte at a time, so none is lost."""
    line = b""
    while byte := os.read(0, 1):
        if byte == b"\n":
            yield line.decode("ascii").split()
            line = b""
        else:
            line += byte


def _expect(orders: Iterator[list[str]], word: str) -> list[str]:
    order = next(orders, [])
    if order[:1] != [word]:
        raise SystemExit(f"expected {word}")
    return order


def _say(event: str, **details) -> None:
    os.write(1, json.dumps({"event": event, **details}).encode("ascii") + b"\n")


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
