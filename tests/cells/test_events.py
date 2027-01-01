import json
import unittest

from control_plane.cells import events

BLOCKED = {
    "event": events.BLOCKED, "items": [["tcp", "192.0.2.1", 443, 1]], "more": 0, "lost": False,
}
ENDED = {"event": events.ENDED, "code": 0}


class EventsTest(unittest.TestCase):
    def test_what_the_guard_says(self):
        for event in (
            BLOCKED, ENDED, {**BLOCKED, "items": []}, {"event": events.WAITING},
            {"event": events.PROBED, "reached": ["fe80::1"], "gateway": True},
            {"event": events.GUARDED}, {"event": events.OPENED},
        ):
            self.assertEqual(event, events.read(json.dumps(event).encode()))

    def test_everything_else_is_refused(self):
        def item(*changed):
            return {**BLOCKED, "items": [list(changed)]}

        for event in (
            [], 1, {}, {"event": ["x"]}, {"event": "other"}, {"event": events.WAITING, "x": 1},
            {**ENDED, "code": "0"}, {**ENDED, "code": True}, {**ENDED, "code": 10**6},
            {"event": events.PROBED, "reached": [1], "gateway": True},
            {"event": events.PROBED, "reached": [], "gateway": 1},
            {**BLOCKED, "items": [[]]}, {**BLOCKED, "more": -1}, {**BLOCKED, "lost": 0},
            {**BLOCKED, "items": BLOCKED["items"] * 201},
            item("tcp", "x", 1, 0), item("tcp", "x", 1, -5), item("tcp", "x", 1, "9"),
            item("tcp", "x", 1, 1.5), item("tcp", "x", 1, 10**12), item("tcp", "x", -1, 1),
            item("tcp", chr(0xD800), 1, 1), item("tcp", "a\nb", 1, 1),
            item("tcp", "x" * 101, 1, 1), item(["tcp"], "x", 1, 1),
        ):
            with self.assertRaises(ValueError, msg=str(event)):
                events.read(json.dumps(event).encode())
        for line in (b"", b"x", b"\xff", b"[" * 200_000, b'{"event": "ended", "code": NaN}'):
            with self.assertRaises(ValueError):
                events.read(line)
