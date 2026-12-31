import copy
import json
from collections.abc import Iterator
from typing import Any
from unittest import mock

from control_plane.evidence import ledger, manifest, names
from control_plane.evidence.canonical import digest, parse
from control_plane.evidence.errors import Refusal
from control_plane.evidence.fields import NOT_APPLICABLE
from control_plane.evidence.ledger import (
    ATTRIBUTION,
    BODIES,
    HEAD_FILE,
    LEDGER_FILE,
    Kind,
)
from control_plane.evidence.manifest import RunKind, start_run
from control_plane.evidence.signing import CONTENT
from control_plane.evidence.worktree import inspect
from tests.cells.samples import CELL_BODIES
from tests.evidence.json_schema import is_valid
from tests.evidence.ledger_support import LedgerTest
from tests.evidence.record_run import CONDITIONS, RESULTS_SHA256, RUN
from tests.evidence.repository_support import ROOT, Repository
from tests.evidence.test_fields import IMPOSSIBLE_TIMES, REAL_TIMES

ENTRY = "ledger-entry"
HEAD = "ledger-head"
MANIFEST = "run-manifest"

WITH_EVERYTHING = {
    **CONDITIONS,
    names.SANDBOX: {
        names.RUNTIME: {names.NAME: "a-runtime", names.VERSION: "1.0"},
        names.IMAGE_DIGEST: "sha256:" + digest("image"),
        names.ISOLATION_LEVEL: "a kernel per cell",
        names.NETWORK_POLICY_SHA256: digest("policy"),
    },
    names.MODELS: [
        {
            names.ROLE_CLASS: "builder",
            names.TIER: "T2",
            names.MODEL: "m",
            names.EFFORT: "low",
        }
    ],
    names.HARNESS: {names.NAME: "an-agent", names.VERSION: "1.0"},
}
WRONG_VALUES = [
    *(None, "", " ", -1, True, [], {}, "x\ny", {NOT_APPLICABLE: ""}),
    *REAL_TIMES,
    *IMPOSSIBLE_TIMES,
]


def schema(name: str) -> dict[str, Any]:
    return json.loads((ROOT / "schemas" / f"{name}.schema.json").read_text())


class SchemaTest(LedgerTest):
    """The schemas say the same as the code, seen from real output."""

    def setUp(self) -> None:
        super().setUp()
        with open(self.ledger_file, "ab") as file:
            file.write(b"stray")
        self.ledger = self.open()
        repository = Repository.with_code(self.folder / "repository")
        state = inspect(repository.folder)
        self.manifests = []
        with mock.patch.object(manifest, "inspect_running_code", return_value=state):
            for conditions in (CONDITIONS, WITH_EVERYTHING):
                run = start_run(self.ledger, RUN, RunKind.RUN)
                signed = run.finish(conditions, RESULTS_SHA256)
                self.manifests.append(parse(signed))
        attribution = {n: 1 if n == names.ATTEMPT else "operator-1" for n in ATTRIBUTION}
        self.ledger.append(
            Kind.RUN_REFUSED,
            {names.RUN_ID: RUN, names.REASONS: [{names.REASON: "a"}]},
            attribution,
        )
        for kind, body in CELL_BODIES.items():
            self.ledger.append(kind, body)

    def test_real_entries(self):
        entries = self.entries()
        self.assertEqual(set(BODIES), {entry[names.KIND] for entry in entries})
        for entry in entries:
            self.assertTrue(is_valid(entry, schema(ENTRY)), entry)

    def test_real_head(self):
        head = parse((self.place / HEAD_FILE).read_bytes())
        self.assertTrue(is_valid(head, schema(HEAD)), head)

    def test_real_manifests(self):
        for document in self.manifests:
            self.assertTrue(is_valid(document, schema(MANIFEST)), document)

    def test_schema_and_code_refuse_the_same_entries(self):
        for entry in {e[names.KIND]: e for e in self.entries()}.values():
            self.compare(schema(ENTRY), entry, ledger._check_content)

    def test_schema_and_code_refuse_the_same_heads(self):
        head = parse((self.place / HEAD_FILE).read_bytes())
        self.compare(
            schema(HEAD)["properties"][CONTENT],
            head[CONTENT],
            lambda value: ledger._check_head(value, HEAD),
            root=schema(HEAD),
        )

    def test_schema_and_code_refuse_the_same_manifests(self):
        for document in self.manifests:
            self.compare(
                schema(MANIFEST)["properties"][CONTENT],
                document[CONTENT],
                lambda value: manifest._check_manifest(value, MANIFEST),
                root=schema(MANIFEST),
            )

    def compare(self, part: dict, good: dict, check, root: dict = {}) -> None:
        """Damages each field in every way, and asks both for an opinion."""

        def code_accepts(value: Any) -> bool:
            try:
                check(value)
            except Refusal:
                return False
            return True

        self.assertTrue(code_accepts(good))
        for path, damaged in self.damaged(good):
            self.assertEqual(
                code_accepts(damaged), is_valid(damaged, part, root or part), path
            )

    @staticmethod
    def damaged(good: dict) -> Iterator[tuple[str, dict]]:
        def places(value: Any, above: tuple = ()) -> Iterator[tuple]:
            names = value if isinstance(value, dict) else range(len(value))
            for name in names:
                yield (*above, name)
                if isinstance(value[name], dict | list):
                    yield from places(value[name], (*above, name))

        def at(value: Any, path: tuple) -> Any:
            for name in path:
                value = value[name]
            return value

        for path in places(good):
            if path[0] == names.BODY and names.MANIFEST in path[:-1]:
                continue  # an entry checks only that there is a manifest
            removed = copy.deepcopy(good)
            del at(removed, path[:-1])[path[-1]]
            yield f"{path} removed", removed
            for wrong in WRONG_VALUES:
                changed = copy.deepcopy(good)
                at(changed, path[:-1])[path[-1]] = wrong
                yield f"{path} = {wrong!r}", changed
            if isinstance(at(good, path), dict):
                more = copy.deepcopy(good)
                at(more, path)["more"] = "x"
                yield f"{path} with more", more
        yield "with more", {**good, "more": "x"}
