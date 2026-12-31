from control_plane.cells.attempts import Attempts
from control_plane.evidence import names
from control_plane.evidence.ledger import Kind, Source
from tests.gateway.support import DoorTest

LIMIT = 3
TARGET = "tcp 192.0.2.1 port 443"
REASON = "blocked"


class AttemptsTest(DoorTest):
    def setUp(self) -> None:
        super().setUp()
        self.stopped: list[int] = []
        self.attempts = Attempts(
            self.ledger, self.visitor.attribution, LIMIT,
            lambda: self.stopped.append(self.attempts._counted),
        )

    def add(self, target: str = TARGET, counted: bool = True, times: int = 1) -> None:
        self.attempts.add(Source.GUARD, target, REASON, counted, times)

    def test_the_third_counted_one_stops_the_cell_once(self):
        self.add()
        self.add(counted=False, times=10)
        self.add()
        self.assertEqual([], self.stopped)
        self.add()
        self.add()
        self.assertEqual([LIMIT], self.stopped)

    def test_many_at_once_stop_it_too(self):
        self.add(times=LIMIT + 10)
        self.assertEqual([LIMIT + 10], self.stopped)

    def test_one_entry_for_each_target_and_then_a_total(self):
        for _ in range(5):
            self.add()
        (entry,) = self.entries(Kind.CELL_ATTEMPT)
        self.assertEqual(self.visitor.attribution, entry[names.ATTRIBUTION])
        self.assertEqual(TARGET, entry[names.BODY][names.TARGET])
        self.assertEqual([5], [t[names.COUNT] for t in self.attempts.totals()])

    def test_a_scan_does_not_fill_the_ledger(self):
        for port in range(3000):
            self.add(f"tcp 192.0.2.1 port {port}")
        self.assertEqual(50, len(self.bodies(Kind.CELL_ATTEMPT)))
        totals = self.attempts.totals()
        self.assertLessEqual(len(totals), 51)
        self.assertEqual(3000, sum(total[names.COUNT] for total in totals))
