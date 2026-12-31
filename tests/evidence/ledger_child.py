"""Another program that uses a ledger. It says which entries it was told are safe.

ledger_child.py FOLDER KEY ACTION NAME COUNT [STEP MOMENT]
With STEP and MOMENT it is killed there.
"""

import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[2]))

from control_plane.evidence import names  # noqa: E402
from control_plane.evidence.ledger import Disk, Kind, Ledger  # noqa: E402
from tests.evidence.bad_disks import KillingDisk, Moment  # noqa: E402
from tests.evidence.support import public  # noqa: E402

CREATE = "create"
APPEND = "append"


def main() -> None:
    folder, key, action, name, count, *kill = sys.argv[1:]
    disk = KillingDisk(int(kill[0]), Moment(kill[1])) if kill else Disk()
    place, private = Path(folder), Path(key)
    if action == CREATE:
        ledger = Ledger.create(place, private, public(private), "machine-1", disk=disk)
    else:
        ledger = Ledger.open(place, private, public(private), disk=disk)
    for number in range(int(count)):
        run = f"{name}-{number}"
        ledger.append(
            Kind.RUN_REFUSED, {names.RUN_ID: run, names.REASONS: [{names.REASON: "a-test"}]}
        )
        print(run, flush=True)


if __name__ == "__main__":
    main()
