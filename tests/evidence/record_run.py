"""Records one pretend run with the evidence code this script lies next to.

record_run.py LEDGER PRIVATE_KEY MANIFEST [COMMAND]
The command is what "happens during the run". Exit code 1 means refused.
"""

import subprocess
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[2]))

from control_plane.evidence import names  # noqa: E402
from control_plane.evidence.canonical import digest  # noqa: E402
from control_plane.evidence.errors import Refusal  # noqa: E402
from control_plane.evidence.fields import NOT_APPLICABLE  # noqa: E402
from control_plane.evidence.ledger import Ledger  # noqa: E402
from control_plane.evidence.manifest import RunKind, start_run  # noqa: E402

RUN = "run-1"
MACHINE = "machine-1"
NO_CELLS = {NOT_APPLICABLE: "no cells before step 2.2"}
NO_MODEL = {NOT_APPLICABLE: "this run calls no model"}
CONDITIONS = {
    names.CANDIDATE: {names.NAME: "evidence-ledger", names.VERSION: "step-2.1"},
    names.SANDBOX: {
        names.RUNTIME: NO_CELLS,
        names.IMAGE_DIGEST: NO_CELLS,
        names.ISOLATION_LEVEL: NO_CELLS,
        names.NETWORK_POLICY_SHA256: NO_CELLS,
    },
    names.MODELS: NO_MODEL,
    names.HARNESS: NO_MODEL,
    names.MACHINE_CLASS: "a throwaway test",
    names.MACHINE: MACHINE,
    names.OPERATOR: "operator-1",
}
RESULTS_SHA256 = digest({"pretend": "results"})


def main() -> int:
    ledger_folder, private_key, manifest, *command = sys.argv[1:]
    place, key = Path(ledger_folder), Path(private_key)
    keys = (key, key.with_name(key.name + ".pub"))
    try:
        if place.exists():
            ledger = Ledger.open(place, *keys)
        else:
            ledger = Ledger.create(place, *keys, MACHINE)
        run = start_run(ledger, key, RUN, RunKind.RUN)
        if command:
            subprocess.run(command[0], shell=True, check=True)
        signed = run.finish(CONDITIONS, RESULTS_SHA256)
    except Refusal as refusal:
        print("refused:", refusal)
        return 1
    Path(manifest).write_bytes(signed)
    print("signed: a manifest for", RUN)
    return 0


if __name__ == "__main__":
    sys.exit(main())
