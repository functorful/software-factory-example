import json
import tempfile
import unittest
from pathlib import Path

from control_plane.cells.errors import CellReason, CellRefusal
from control_plane.cells.policy import FILE, Policy


class PolicyTest(unittest.TestCase):
    def read(self, text: str) -> Policy:
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder, "policy.json")
            path.write_text(text)
            return Policy.read(path)

    def test_the_real_one(self):
        policy = Policy.read()
        self.assertEqual("10.213.0.0/24", policy.subnets[0][0])
        self.assertEqual(256, len(policy.subnets))
        self.assertTrue(all(v6.startswith("fd") for _, v6 in policy.subnets))
        self.assertIn(100, policy.bridges)
        self.assertEqual(3, policy.limits.attempts)

    def test_says_where_the_kernel_comes_from(self):
        """Setup on the next machine needs the same file."""
        kernel = json.loads(FILE.read_text())["kernel"]
        source = kernel["source"]
        self.assertTrue(source["archive"].startswith("https://"), source)
        self.assertEqual(kernel["file"], Path(source["member"]).name)

    def test_any_change_gives_another_hash(self):
        text = FILE.read_text().replace('"attempts": 3', '"attempts": 4')
        self.assertNotEqual(Policy.read().sha256, self.read(text).sha256)

    def test_refuses_missing_and_unknown_fields(self):
        good = json.loads(FILE.read_text())
        for part in (good, good["limits"], good["ports"], good["kernel"],
                     good["kernel"]["source"]):
            name, value = part.popitem()
            for changed in ({}, {name: value, "more": 1}):
                part.update(changed)
                with self.assertRaises(CellRefusal) as caught:
                    self.read(json.dumps(good))
                self.assertEqual(CellReason.POLICY_INVALID, caught.exception.reason)
                for added in changed:
                    del part[added]
            part[name] = value
