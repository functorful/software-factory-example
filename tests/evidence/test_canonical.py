import json
from pathlib import Path

from control_plane.evidence.canonical import (
    MAX_INTEGER,
    canonical,
    digest,
    parse,
    parse_canonical,
)
from control_plane.evidence.errors import Reason
from tests.evidence.support import EvidenceTest

# The blueprint's example plan. Its example task quotes this hash as plan_sha256.
EXAMPLE = Path(__file__).parent / "fixtures" / "blueprint-example-plan.json"
EXAMPLE_HASH = "567e9051291c770406a4c955bea3c998b05f533bc8f12abaa23b981961e00332"

HALF_A_CHARACTER = chr(0xD800)
DEEP = 100_000
LINE_SEPARATOR = chr(0x2028)


class CanonicalTest(EvidenceTest):
    def test_hash_of_the_blueprint_example(self):
        self.assertEqual(EXAMPLE_HASH, digest(parse(EXAMPLE.read_bytes())))

    def test_keys_sorted_no_spaces_utf8(self):
        self.assertEqual(
            '{"a":[1,true,null],"b":"é"}'.encode(),
            canonical({"b": "é", "a": [1, True, None]}),
        )

    def test_reads_back_what_it_wrote(self):
        value = {"text": 'line\nbreak "quoted" 🙂' + LINE_SEPARATOR, "n": -MAX_INTEGER}
        self.assertEqual(value, parse_canonical(canonical(value)))

    def test_refuses_values_two_programs_could_read_differently(self):
        cases = [
            (Reason.FLOAT, {"a": 1.5}),
            (Reason.FLOAT, {"a": [float("nan")]}),
            (Reason.INTEGER_TOO_LARGE, {"a": MAX_INTEGER + 1}),
            (Reason.KEY_NOT_ASCII, {"é": 1}),
            (Reason.KEY_NOT_ASCII, {1: 1}),
            (Reason.NOT_UTF8, {"a": HALF_A_CHARACTER}),
            (Reason.NOT_JSON, {"a": b"bytes"}),
            (Reason.NOT_JSON, {"a": (1, 2)}),
        ]
        for reason, value in cases:
            with self.subTest(value=repr(value)):
                self.assert_refused(reason, canonical, value)

    def test_refuses_a_value_nested_too_deeply(self):
        value = []
        for _ in range(DEEP):
            value = [value]
        self.assert_refused(Reason.NOT_JSON, canonical, value)

    def test_refuses_text_two_programs_could_read_differently(self):
        cases = [
            (Reason.DUPLICATE_KEY, b'{"a":1,"a":1}'),
            (Reason.DUPLICATE_KEY, b'[{"b":{"a":1,"a":2}}]'),
            (Reason.FLOAT, b'{"a":1.0}'),
            (Reason.FLOAT, b'{"a":1e3}'),
            (Reason.FLOAT, b'{"a":NaN}'),
            (Reason.FLOAT, b'{"a":-Infinity}'),
            (Reason.INTEGER_TOO_LARGE, b'{"a":9007199254740992}'),
            (Reason.INTEGER_TOO_LARGE, b"9" * 5000),
            (Reason.KEY_NOT_ASCII, '{"é":1}'.encode()),
            (Reason.NOT_UTF8, b'{"a":"' + bytes([0xFF]) + b'"}'),
            (Reason.NOT_UTF8, json.dumps(HALF_A_CHARACTER).encode()),
            (Reason.NOT_JSON, b'{"a":1'),
            (Reason.NOT_JSON, b""),
            (Reason.NOT_JSON, b"[" * 100_000),
            (Reason.NOT_JSON, b"[" * DEEP + b"]" * DEEP),
        ]
        for reason, data in cases:
            with self.subTest(data=data[:40]):
                self.assert_refused(reason, parse, data)

    def test_refuses_the_same_value_written_in_another_way(self):
        value = {"a": "é", "b": 0}
        self.assertEqual(value, parse_canonical(canonical(value)))
        others = [
            json.dumps(value).encode(),
            '{"b":0,"a":"é"}'.encode(),
            '{"a":"é","b":-0}'.encode(),
            canonical(value) + b"\n",
        ]
        for data in others:
            with self.subTest(data=data):
                self.assertEqual(value, parse(data))
                self.assert_refused(Reason.NOT_CANONICAL, parse_canonical, data)
