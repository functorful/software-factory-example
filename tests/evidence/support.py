"""What the evidence tests share."""

import unittest

from control_plane.evidence.errors import Reason, Refusal


class EvidenceTest(unittest.TestCase):
    """Records every reason it saw, so that the attack list can print them."""

    def setUp(self) -> None:
        self.seen: list[Reason] = []

    def assert_refused(self, reason: Reason, call, *arguments, **named) -> Refusal:
        with self.assertRaises(Refusal) as caught:
            call(*arguments, **named)
        self.assertEqual(reason, caught.exception.reason, str(caught.exception))
        self.seen.append(caught.exception.reason)
        return caught.exception
