"""Signs the manifest of a run with one real cell. For a clean copy of this repository.

record_cell_run.py FOLDER

Puts the manifest, the ledger and the public key into the folder. The factory's own code
opens the gate, without any switch of the tests. Exit code 1 means refused.
"""

import shutil
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[2]))

from control_plane.cells.cell import Cells, Task  # noqa: E402
from control_plane.cells.errors import CellRefusal  # noqa: E402
from control_plane.evidence import names  # noqa: E402
from control_plane.evidence.errors import Refusal  # noqa: E402
from control_plane.evidence.manifest import RunKind, start_run  # noqa: E402
from tests.cells.support import CellTest  # noqa: E402
from tests.evidence.record_run import CONDITIONS, RESULTS_SHA256, RUN  # noqa: E402

MANIFEST = "manifest.json"
LEDGER = "ledger"
PUBLIC_KEY = "key.pub"


class Recording(CellTest):
    cells_class = Cells

    def runTest(self) -> None:
        pass


def main() -> int:
    folder = Path(sys.argv[1])
    recording = Recording()
    recording.setUp()
    try:
        run = start_run(recording.ledger, RUN, RunKind.RUN)
        cell = recording.cells.start(Task(("true",), attribution={names.RUN_ID: RUN}))
        cell.open_gate()
        cell.wait()
        signed = run.finish(CONDITIONS, RESULTS_SHA256)
        (folder / MANIFEST).write_bytes(signed)
        shutil.copytree(recording.place, folder / LEDGER)
        shutil.copy(recording.public_key, folder / PUBLIC_KEY)
    except (CellRefusal, Refusal) as refusal:
        print("refused:", refusal)
        return 1
    finally:
        recording.doCleanups()
    print("signed: a manifest for", RUN)
    return 0


if __name__ == "__main__":
    sys.exit(main())
