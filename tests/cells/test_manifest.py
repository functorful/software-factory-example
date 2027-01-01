"""The manifest of a run with a real cell says what the cell really was."""

from control_plane.cells.errors import CellReason
from control_plane.cells.policy import Policy
from control_plane.evidence import names
from control_plane.evidence.canonical import digest, parse
from control_plane.evidence.ledger import (
    LEDGER_FILE, FirewallRule, IsolationLevel, Kind, verify_ledger,
)
from control_plane.evidence.manifest import verify_manifest
from tests.cells.record_cell_run import LEDGER, MANIFEST, PUBLIC_KEY
from tests.cells.support import CellTest, said
from tests.evidence.record_run import RUN
from tests.evidence.repository_support import ROOT, Repository, run_python

RECORD_CELL_RUN = "tests/cells/record_cell_run.py"
POLICY_FILE = "control_plane/cells/policy.json"
PRINT_KERNEL = """
import json
print(json.dumps(open("/proc/sys/kernel/random/boot_id").read()))
"""


class CellManifestTest(CellTest):
    def test_real_values_in_a_signed_manifest(self):
        repository = Repository.with_code(self.folder / "repository")
        recorded = self.folder / "recorded"
        recorded.mkdir()
        result = run_python(
            repository.folder / RECORD_CELL_RUN, recorded, cwd=repository.folder
        )
        if CellReason.FIREWALL_RULE_MISSING in result.stdout:
            self.skipTest("no cell starts here without the firewall rule")
        self.assertEqual(0, result.returncode, result.stdout + result.stderr)
        key = recorded / PUBLIC_KEY
        content = verify_manifest((recorded / MANIFEST).read_bytes(), key, repository.folder)
        # Asked from the runtime and read from the file here, and not taken from the run.
        policy = Policy.read()
        self.assertEqual(
            {
                names.RUNTIME: {
                    names.NAME: policy.runtime_name,
                    names.VERSION: self.runtime.version(),
                },
                names.IMAGE_DIGEST: self.runtime.image_digest(
                    f"factory.invalid/cell:{policy.image_digest[7:19]}"
                ),
                names.ISOLATION_LEVEL: IsolationLevel.KERNEL_PER_CELL,
                names.NETWORK_POLICY_SHA256: digest(
                    parse((ROOT / POLICY_FILE).read_bytes())
                ),
            },
            content[names.SANDBOX],
        )
        self.assert_ledger_agrees(recorded / LEDGER, key, content)

    def assert_ledger_agrees(self, place, key, content) -> None:
        verify_ledger(place, key)
        entries = [parse(line) for line in (place / LEDGER_FILE).read_bytes().splitlines()]
        (started,) = [e for e in entries if e[names.KIND] == Kind.CELL_STARTED]
        self.assertEqual(RUN, started[names.ATTRIBUTION][names.RUN_ID])
        self.assertEqual(FirewallRule.VERIFIED, started[names.BODY][names.FIREWALL_RULE])
        for name, value in content[names.SANDBOX].items():
            self.assertEqual(value, started[names.BODY][name])

    def test_each_cell_has_its_own_kernel(self):
        """A kernel makes up this number when it starts. Cells that share one agree on it."""
        cells = [self.cells.start(self.task(PRINT_KERNEL)) for _ in range(2)]
        for cell in cells:
            cell.open_gate()
        kernels = {said(cell.wait()) for cell in cells}
        self.assertEqual(2, len(kernels))


del CellTest  # so that it is not run as a test of its own
