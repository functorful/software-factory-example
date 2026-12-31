"""A control plane that opens a cell and then waits to be killed. For one test."""

import sys
import time
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[2]))

from tests.cells import support  # noqa: E402


class Dying(support.CellTest):
    def runTest(self) -> None:
        pass


def main() -> None:
    folder = Path(sys.argv[1])
    test = Dying()
    test.setUp()
    test.cells.close()
    test.state = folder / "state"
    test.cells = test.make_cells()
    cell = test.cells.start(test.task("import time; time.sleep(600)"))
    cell.open_gate()
    print("open", flush=True)
    time.sleep(600)


main()
