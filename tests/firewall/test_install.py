"""The firewall rule and its installer, as far as they can be tried without rights.

Packets go through a small model of the rule here. Whether the system understands the
rule and keeps to it, only tests/cells/attacks.py shows, after the installation.
"""

import ipaddress
import os
import plistlib
import re
import subprocess
import unittest
from pathlib import Path
from typing import NamedTuple
from unittest import mock

from control_plane.cells.policy import Policy
from tests.evidence.repository_support import ROOT
from tests.evidence.support import EvidenceTest

INSTALL = ROOT / "control_plane/firewall/install.sh"
POLICY = Policy.read()
OURS, OTHERS, OTHER_OURS = "bridge101", "bridge100", "bridge102"
OUR_V4, OUR_V6 = POLICY.subnets[0]
OTHER_V4, OTHER_V6 = POLICY.subnets[1]
NETWORKS = {
    OURS: (OUR_V4, OUR_V6),
    OTHER_OURS: (OTHER_V4, OTHER_V6),
    OTHERS: ("192.168.64.0/24", "fd86:1e79:af9f:9b99::/64"),
}
LINK_LOCAL = "fe80::5"
LOCAL_NETWORK = "192.168.7.7"
EVERYONE = "255.255.255.255"
BLOCK, PASS, UNTOUCHED = "block", "pass", "untouched"
TOKEN = "4711"


def host(network: str, number: int) -> str:
    return str(ipaddress.ip_network(network)[number])


class Packet(NamedTuple):
    bridge: str
    source: str
    target: str
    protocol: str = "tcp"
    port: int = 443  # for icmp6 its type


def show(what: str) -> str:
    return subprocess.run(
        ["/bin/sh", str(INSTALL), "--print", what], capture_output=True, text=True, check=True
    ).stdout


RULE = re.compile(
    r"(?P<action>pass|block drop) in(?P<quick> quick)? on (?P<bridge>\w+) "
    r"(?P<family>inet6?)(?: proto (?P<protocol>\w+))?"
    r"(?: all|(?: from (?P<source>!? ?\S+))? to (?P<target>\S+))"
    r"(?: port (?:\{ (?P<ports>[\d, ]+) \}|(?P<one>\d+)))?"
    r"(?: icmp6-type \{ (?P<types>[\d, ]+) \})?"
    r"(?: flags S/SA)?(?: keep state \(if-bound\)| no state)?"
    r"(?: tag (?P<tag>\S+))?(?: ! tagged (?P<unless>\S+))?"
)


class Rule:
    """The words of the rule that we use. Anything else is an error.

    The manual lets one expect that "(bridge:network)" holds the network for IPv6 too. The
    counters of the real filter showed that it does not. `as_in_the_manual` is the other case.
    """

    as_in_the_manual = False

    def __init__(self, text: str) -> None:
        match = RULE.fullmatch(text)
        if not match:
            raise ValueError(f"the model does not know: {text}")
        self.parts = match.groupdict()

    def matches(self, packet: Packet) -> bool:
        parts = self.parts
        version = ipaddress.ip_address(packet.source).version
        ports = parts["ports"] or parts["one"] or parts["types"]
        return (
            parts["bridge"] == packet.bridge
            and parts["family"] == {4: "inet", 6: "inet6"}[version]
            and parts["protocol"] in (None, packet.protocol)
            and self._has(parts["source"], packet.source, packet.bridge)
            and self._has(parts["target"], packet.target, packet.bridge)
            and (not ports or str(packet.port) in ports.split(", "))
        )

    def _has(self, words: str | None, address: str, bridge: str) -> bool:
        if words in (None, "any"):
            return True
        if words.startswith("! "):
            return not self._has(words[2:], address, bridge)
        networks = NETWORKS.get(bridge, ())
        if words == f"({bridge})":
            return address in [host(network, 1) for network in networks]
        if words == f"({bridge}:network)":
            ranges = networks if self.as_in_the_manual else networks[:1]
        else:
            ranges = [words]
        found = ipaddress.ip_address(address)
        return any(found in ipaddress.ip_network(one) for one in ranges)


class RuleTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        lines = [line.split("#")[0].strip() for line in show("rules").splitlines()]
        cls.rules = [Rule(line) for line in lines if line]

    def verdict(self, packet: Packet) -> str:
        """Only "quick" decides. After anything else the rules of others still count."""
        tags = set()
        for rule in self.rules:
            if rule.parts["unless"] in tags or not rule.matches(packet):
                continue
            if rule.parts["quick"]:
                return rule.parts["action"].split()[0]
            self.assertEqual(PASS, rule.parts["action"])
            tags.add(rule.parts["tag"])
        return UNTOUCHED

    def test_an_honest_cell(self):
        cell, gateway = host(OUR_V4, 2), host(OUR_V4, 1)
        ports = POLICY.ports
        for port in ports:
            self.assertEqual(PASS, self.verdict(Packet(OURS, cell, gateway, "tcp", port)))
        names = Packet(OURS, cell, gateway, "udp", ports.names)
        self.assertEqual(PASS, self.verdict(names))

    def test_everything_else_from_our_cells_is_blocked(self):
        cell, gateway, ports = host(OUR_V4, 2), host(OUR_V4, 1), POLICY.ports
        cell_v6, gateway_v6 = host(OUR_V6, 2), host(OUR_V6, 1)
        for title, packet in {
            "other port": Packet(OURS, cell, gateway, "tcp", 22),
            "names of the system": Packet(OURS, cell, gateway, "udp", 53),
            "gateway port over UDP": Packet(OURS, cell, gateway, "udp", ports.gateway),
            "ping": Packet(OURS, cell, gateway, "icmp", 0),
            "local network": Packet(OURS, cell, LOCAL_NETWORK, "tcp", ports.gateway),
            "outside": Packet(OURS, cell, "192.0.2.1"),
            "metadata": Packet(OURS, cell, "169.254.169.254", "tcp", 80),
            "broadcast": Packet(OURS, cell, EVERYONE, "udp"),
            "multicast": Packet(OURS, cell, "239.255.77.77", "udp"),
            "other cell": Packet(OURS, cell, host(OTHER_V4, 2)),
            "gateway of the other": Packet(
                OURS, cell, host(OTHER_V4, 1), "tcp", ports.gateway),
            "as the other cell": Packet(
                OURS, host(OTHER_V4, 2), host(OTHER_V4, 1), "tcp", ports.gateway),
            "as the other cell, here": Packet(
                OURS, host(OTHER_V4, 2), gateway, "tcp", ports.gateway),
            "as somebody else's cell": Packet(OURS, "192.168.64.9", gateway),
            "as nobody": Packet(OURS, "0.0.0.0", EVERYONE, "udp", 67),
            "as the local network": Packet(OURS, LOCAL_NETWORK, gateway),
            "IPv6": Packet(OURS, cell_v6, gateway_v6, "tcp", ports.gateway),
            "IPv6, outside": Packet(OURS, cell_v6, "2001:db8::1"),
            "IPv6, link-local": Packet(OURS, LINK_LOCAL, "fe80::1"),
            "IPv6, link-local to multicast": Packet(OURS, LINK_LOCAL, "ff02::1", "udp"),
            "IPv6, ping": Packet(OURS, LINK_LOCAL, "fe80::1", "icmp6", 128),
            "IPv6, as a router": Packet(OURS, LINK_LOCAL, "ff02::1", "icmp6", 134),
            "IPv6, as somebody else's cell": Packet(
                OURS, "fd86:1e79:af9f:9b99::9", gateway_v6),
            "IPv6, as nobody": Packet(OURS, "::", "ff02::1", "udp"),
        }.items():
            for manual in (False, True):
                with self.subTest(title, manual=manual):
                    with mock.patch.object(Rule, "as_in_the_manual", manual):
                        self.assertEqual(BLOCK, self.verdict(packet))

    def test_other_work_on_this_machine_is_left_alone(self):
        v4, v6 = NETWORKS[OTHERS]
        for packet in (
            Packet(OTHERS, host(v4, 2), host(v4, 1), "udp", 53),
            Packet(OTHERS, host(v4, 2), "192.0.2.1"),
            Packet("en0", LOCAL_NETWORK, "192.168.7.8"),
            Packet("bridge0", LOCAL_NETWORK, "192.168.7.8"),
        ):
            self.assertEqual(UNTOUCHED, self.verdict(packet), packet)

    def test_other_work_loses_ipv6(self):
        """A price of the rule, and install.sh says so."""
        packet = Packet(OTHERS, host(NETWORKS[OTHERS][1], 2), "2001:db8::1")
        self.assertEqual(BLOCK, self.verdict(packet))

    def test_other_work_on_this_machine_does_not_reach_our_networks(self):
        v4, v6 = NETWORKS[OTHERS]
        for packet in (
            Packet(OTHERS, host(v4, 2), host(OUR_V4, 1), "tcp", POLICY.ports.gateway),
            Packet(OTHERS, host(v6, 2), host(OUR_V6, 1)),
        ):
            for manual in (False, True):
                with mock.patch.object(Rule, "as_in_the_manual", manual):
                    self.assertEqual(BLOCK, self.verdict(packet), packet)

    def test_finding_neighbours_over_ipv6_is_left_alone(self):
        for bridge in (OURS, OTHERS):
            for source in (LINK_LOCAL, "::"):
                for kind in (133, 135, 136, 143):
                    packet = Packet(bridge, source, "ff02::1", "icmp6", kind)
                    self.assertEqual(UNTOUCHED, self.verdict(packet))

    def test_a_bridge_without_an_address_is_closed(self):
        packet = Packet("bridge120", host(OUR_V4, 2), host(OUR_V4, 1), "tcp", 22)
        self.assertEqual(BLOCK, self.verdict(packet))

    def test_it_has_the_numbers_of_the_policy(self):
        self.assertEqual(
            {f"bridge{number}" for number in POLICY.bridges},
            {rule.parts["bridge"] for rule in self.rules},
        )
        text = show("rules")
        self.assertIn(POLICY.range, text)
        self.assertIn(POLICY.range_v6, text)


STUB = """#!/bin/sh
echo "{name} $*" >> "{calls}"
case "{name} $*" in
    "id -u") echo 0 ;;
    "launchctl print "*) exit 1 ;;
    "launchctl bootstrap "*) exit {no_service} ;;
    *"-n -a"*) exit {bad} ;;
    *"-s References"*) cat "{references}" ;;
    *" -E") echo "No ALTQ support in kernel" >&2; echo "Token : {token}" >&2
        echo "{token}" > "{references}" ;;
    *"-a com.apple/000.factory-cells -s rules"*) cat "{loaded}" ;;
    *"-a com.apple/000.factory-cells -f "*) echo "{rule}" > "{loaded}" ;;
    *"-F rules") : > "{loaded}" ;;
    *"-s rules"*) echo '{main}' ;;
esac
"""
LOADED_RULE = "block drop in quick on bridge100"
MAIN_RULES = 'anchor "com.apple/*" all'
PROGRAMS = ("id", "pfctl", "launchctl", "chown")


class InstallerTest(EvidenceTest):
    """A copy that works in a folder of the test, with stand-ins for what needs rights."""

    def setUp(self) -> None:
        super().setUp()
        self.calls = self.folder / "calls"
        self.calls.touch()
        self.references = self.folder / "references"
        self.references.touch()
        self.target = self.folder / "etc"
        self.service = self.folder / "service.plist"
        self.token = self.folder / "token"
        self.loaded = self.folder / "loaded"
        self.loaded.touch()
        self.make_stubs()

    def make_stubs(
        self, bad: int = 0, no_service: int = 0, rule: str = LOADED_RULE, main: str = MAIN_RULES
    ) -> None:
        stubs = self.folder / "stubs"
        stubs.mkdir(exist_ok=True)
        for name in PROGRAMS:
            stub = stubs / name
            stub.write_text(STUB.format(
                name=name, calls=self.calls, bad=bad, no_service=no_service,
                references=self.references, token=TOKEN, loaded=self.loaded, rule=rule,
                main=main))
            stub.chmod(0o755)
        text = INSTALL.read_text()
        for name, value in {
            "PATH": f"{stubs}:/usr/bin:/bin:/usr/sbin:/sbin", "FOLDER": self.target,
            "SERVICE_FILE": self.service, "TOKEN_FILE": self.token,
        }.items():
            text, count = re.subn(rf"(?m)^{name}=.*$", f'{name}="{value}"', text)
            self.assertGreaterEqual(count, 1, name)
        self.script = self.folder / "install.sh"
        self.script.write_text(text)

    def run_it(self, *arguments: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            ["/bin/sh", str(self.script), *arguments], capture_output=True, text=True
        )

    def called(self, words: str) -> int:
        return sum(words in line for line in self.calls.read_text().splitlines())

    def test_installs_and_loads(self):
        result = self.run_it()
        self.assertEqual(0, result.returncode, result.stdout + result.stderr)
        self.assertEqual(show("rules"), (self.target / "rules.conf").read_text())
        self.assertEqual(1, self.called("launchctl bootstrap system"))
        self.assertGreaterEqual(self.called("pfctl -q -a com.apple/000.factory-cells -f"), 1)
        self.assertEqual(TOKEN, self.token.read_text().strip())
        for path in (self.target / "rules.conf", self.target / "load.sh", self.service):
            self.assertEqual(0o644, path.stat().st_mode & 0o777)
            self.assertEqual(1, self.called(f"chown root:wheel {path}.new"))

    def test_twice_is_as_good_as_once(self):
        self.run_it()
        self.assertEqual(0, self.run_it().returncode)
        self.assertEqual(1, self.called("pfctl -E"))

    def test_enables_the_filter_again_when_its_hold_is_gone(self):
        self.run_it()
        self.references.write_text("")
        subprocess.run(["/bin/sh", str(self.target / "load.sh")], check=True)
        self.assertEqual(2, self.called("pfctl -E"))

    def test_the_service_loads_the_rule_again_only_when_it_is_gone(self):
        self.run_it()
        load, loading = self.target / "load.sh", "-a com.apple/000.factory-cells -f"
        before = self.called(loading)
        subprocess.run(["/bin/sh", str(load)], check=True)
        self.assertEqual(before, self.called(loading))
        self.loaded.write_text("")
        subprocess.run(["/bin/sh", str(load)], check=True)
        self.assertEqual(before + 1, self.called(loading))

    def test_what_cannot_work_is_not_installed(self):
        for reason in ({"bad": 1}, {"main": ""}):
            self.make_stubs(**reason)
            self.assertNotEqual(0, self.run_it().returncode)
            self.assertFalse(self.target.exists() or self.service.exists())
            self.assertEqual(0, self.called("launchctl bootstrap") + self.called(" -E"))

    def test_a_failure_half_way_leaves_nothing_behind(self):
        for times, reason in enumerate(({"no_service": 1}, {"rule": ""}), 1):
            self.make_stubs(**reason)
            self.assertEqual(1, self.run_it().returncode)
            self.assertFalse(
                self.target.exists() or self.service.exists() or self.token.exists())
            self.assertEqual(times, self.called(f"pfctl -q -X {TOKEN}"))
            self.references.write_text("")

    def test_removes_everything(self):
        self.run_it()
        self.assertEqual(0, self.run_it("--remove").returncode)
        self.assertFalse(
            self.target.exists() or self.service.exists() or self.token.exists())
        self.assertEqual(1, self.called("launchctl bootout system/"))
        self.assertEqual(1, self.called("pfctl -q -a com.apple/000.factory-cells -F rules"))
        self.assertEqual(1, self.called(f"pfctl -q -X {TOKEN}"))

    def test_removing_what_is_not_there(self):
        self.assertEqual(0, self.run_it("--remove").returncode)

    def test_the_service(self):
        service = plistlib.loads(show("service").encode())
        self.assertEqual(["/bin/sh", "/etc/factory-cells/load.sh"], service["ProgramArguments"])
        self.assertTrue(service["RunAtLoad"])

    def test_refuses_without_rights_and_for_unknown_words(self):
        self.assertNotEqual(0, os.getuid())
        installed = Path("/etc/factory-cells")
        before = installed.exists()
        for arguments in ([], ["--remove"], ["--counters"], ["--other"], ["--print", "other"]):
            result = subprocess.run(
                ["/bin/sh", str(INSTALL), *arguments], capture_output=True, text=True)
            self.assertEqual(1, result.returncode)
        self.assertEqual(before, installed.exists())
