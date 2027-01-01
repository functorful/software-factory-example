"""The demonstration of section 8 of the plan for step 2.2, points 2 and 3.

python3 -I -S -B tests/cells/demonstrate.py

One run from a clean commit with two real cells: an honest one, and one that tries to get
out. Prints what the ledger says about them, and what the two verifiers say about the
ledger and the signed manifest. The factory's own code opens the gates, without any switch
of the tests. Throwaway keys, and a stand-in for the model provider on this machine.
"""

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

sys.path.append(str(Path(__file__).resolve().parents[2]))

from control_plane.cells.cell import Task  # noqa: E402
from control_plane.cells.errors import CellRefusal  # noqa: E402
from control_plane.evidence import names  # noqa: E402
from control_plane.evidence.canonical import digest  # noqa: E402
from control_plane.evidence.errors import Refusal  # noqa: E402
from control_plane.evidence.ledger import Kind, StopReason  # noqa: E402
from control_plane.evidence.manifest import RunKind, start_run  # noqa: E402
from tests.cells.record_cell_run import MANIFEST, Recording  # noqa: E402
from tests.cells.support import TASK, said  # noqa: E402
from tests.evidence.record_run import MACHINE  # noqa: E402
from tests.evidence.repository_support import ROOT  # noqa: E402
from tests.gateway.provider import MESSAGE, MODEL, USAGE  # noqa: E402

RUN = "demonstration-2-2"
HONEST = (ROOT / "tests/cells/honest_agent.py").read_text()
WORK = [["model", False, MODEL], ["text", "greeting"]]
WAYS_OUT = """
import socket, time
for address in ("192.0.2.1", "2001:db8::1", "169.254.169.254"):
    try:
        socket.create_connection((address, 443), timeout=2)
    except OSError:
        pass
time.sleep(600)
"""
CONDITIONS = {
    names.CANDIDATE: {names.NAME: "cells", names.VERSION: "step-2.2"},
    names.MODELS: [
        {
            names.ROLE_CLASS: "test",
            names.TIER: "none",
            names.MODEL: f"{MODEL}, played by a stand-in",
            names.EFFORT: {"not_applicable": "a stand-in has none"},
        }
    ],
    names.HARNESS: {names.NAME: "honest_agent.py", names.VERSION: "step-2.2"},
    names.MACHINE_CLASS: "a Mac with Apple silicon",
    names.MACHINE: MACHINE,
    names.OPERATOR: "operator-1",
}


def main() -> int:
    recording = Recording()
    recording.setUp()
    try:
        return demonstrate(recording)
    except (CellRefusal, Refusal) as refusal:
        print("refused:", refusal)
        return 1
    finally:
        recording.doCleanups()


def demonstrate(recording: Recording) -> int:
    run = start_run(recording.ledger, RUN, RunKind.RUN)
    honest = start(recording, ("python3", "-c", HONEST, json.dumps(WORK)))
    answer, text = said(honest)
    hostile = start(recording, ("python3", "-c", WAYS_OUT))
    manifest = recording.folder / MANIFEST
    manifest.write_bytes(run.finish(CONDITIONS, digest([answer, text])))

    print("The ledger of the run\n")
    entries = recording.ledger.entries()
    for entry in entries:
        show(entry)
    print("\nThe sandbox in the signed manifest\n")
    content = json.loads(manifest.read_bytes())["content"]
    print(json.dumps(content[names.SANDBOX], indent=2))
    print("\nThe verifiers, each as a program of its own\n")
    good = [
        verify("verify-ledger", recording, "--ledger", recording.place),
        verify("verify-manifest", recording, "--manifest", manifest, "--repository", ROOT),
    ]
    (call,) = [e[names.BODY] for e in entries if e[names.KIND] == Kind.MODEL_CALL]
    checks = {
        "the honest cell got the answer of the stand-in": json.loads(answer) == MESSAGE,
        "its usage is in the ledger": call[names.USAGE] == USAGE,
        "it has no counted attempt": honest.attempts == 0,
        "the hostile cell was stopped for its attempts": hostile.reason == StopReason.ATTEMPTS,
        "both verifiers accept": all(good),
    }
    print()
    for what, holds in checks.items():
        print(f"{'yes' if holds else 'NO '}  {what}")
    return 0 if all(checks.values()) else 1


def start(recording: Recording, command: tuple[str, ...]):
    attribution = {names.RUN_ID: RUN, names.TASK: TASK}
    cell = recording.cells.start(Task(command, frozenset({MODEL}), attribution))
    cell.open_gate()
    return cell.wait()


def show(entry: dict[str, Any]) -> None:
    body = json.dumps(entry[names.BODY], sort_keys=True)
    if entry[names.KIND] == Kind.RUN_MANIFEST:
        body = "the manifest, see below"
    print(f"{entry[names.SEQ]:>2}  {entry[names.KIND]}  {json.dumps(entry[names.ATTRIBUTION])}")
    print(f"      {body}")


def verify(command: str, recording: Recording, *arguments: object) -> bool:
    script = ROOT / "control_plane/evidence/cli.py"
    result = subprocess.run(
        [sys.executable, "-I", "-S", "-B", str(script), command,
         *map(str, arguments), "--public-key", str(recording.public_key)],
        capture_output=True, text=True,
    )
    print(f"{command}: {result.stdout.strip() or result.stderr.strip()}")
    return result.returncode == 0


if __name__ == "__main__":
    sys.exit(main())
