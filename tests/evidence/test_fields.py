from control_plane.evidence import fields
from control_plane.evidence.errors import Reason
from tests.evidence.support import EvidenceTest

WHERE = "time"
REAL_TIMES = [
    "2026-01-01T00:00:00.000000Z",
    "2026-12-31T23:59:59.999999Z",
    "2028-02-29T12:00:00.000000Z",  # a leap year
]
IMPOSSIBLE_TIMES = [
    "2026-02-31T12:00:00.000000Z",
    "2026-02-29T12:00:00.000000Z",  # not a leap year
    "2026-13-01T12:00:00.000000Z",
    "2026-00-01T12:00:00.000000Z",
    "2026-01-00T12:00:00.000000Z",
    "0000-01-01T12:00:00.000000Z",
    "2026-01-01T24:00:00.000000Z",
    "2026-01-01T12:60:00.000000Z",
    "2026-01-01T12:00:60.000000Z",
]
OTHER_FORMS = [
    "2026-1-1T12:00:00.000000Z",
    "2026-01-01T12:00:00Z",
    "2026-01-01T12:00:00.000000+00:00",
    "2026-01-01T12:00:00.000000Z\n",
]


class TimeTest(EvidenceTest):
    def test_accepts_real_times(self):
        for time in REAL_TIMES:
            with self.subTest(time=time):
                fields.utc_time(time, WHERE)

    def test_refuses_times_that_do_not_exist(self):
        self.assert_all_refused(IMPOSSIBLE_TIMES)

    def test_refuses_other_ways_to_write_a_time(self):
        self.assert_all_refused(OTHER_FORMS)

    def assert_all_refused(self, times: list[str]) -> None:
        for time in times:
            with self.subTest(time=time):
                self.assert_refused(Reason.FIELD_INVALID, fields.utc_time, time, WHERE)
