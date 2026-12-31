"""What the evidence tests share. All keys, ledgers and repositories are throwaway."""

import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from control_plane.evidence.errors import Reason, Refusal


def make_key(folder: Path, name: str = "evidence") -> Path:
    """A throwaway key pair. Returns the private file, the public one ends in .pub."""
    key = folder / name
    subprocess.run(
        ["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-C", name, "-f", str(key)],
        check=True,
    )
    return key


def public(key: Path) -> Path:
    return key.with_name(key.name + ".pub")


class EvidenceTest(unittest.TestCase):
    """Records every reason it saw, so that the attack list can print them."""

    def setUp(self) -> None:
        self.seen: list[Reason] = []
        self.folder = Path(tempfile.mkdtemp(prefix="evidence-test-")).resolve()
        self.addCleanup(shutil.rmtree, self.folder)

    def assert_refused(self, reason: Reason, call, *arguments, **named) -> Refusal:
        with self.assertRaises(Refusal) as caught:
            call(*arguments, **named)
        self.assertEqual(reason, caught.exception.reason, str(caught.exception))
        self.seen.append(caught.exception.reason)
        return caught.exception
