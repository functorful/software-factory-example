"""A gateway with doors for two cells, in a process of its own. For one test.

python3 door_child.py FOLDER PROVIDER_PORT

Prints the two ports. After a line of input it prints how much memory it has used at most,
and how long a thread that only wanted to sleep for a moment had to wait at most.
"""

import json
import resource
import sys
import threading
import time
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[2]))

from control_plane.evidence import names  # noqa: E402
from control_plane.evidence.ledger import Ledger, Source  # noqa: E402
from control_plane.gateway.gateway import Gateway, Provider  # noqa: E402
from control_plane.gateway.key import read_key  # noqa: E402
from control_plane.wire.listen import Listener, Visitor  # noqa: E402
from tests.evidence.support import make_key, public  # noqa: E402
from tests.gateway.provider import MODEL  # noqa: E402

HOME, LOOPBACK = "127.0.0.1", "lo0"
MOMENT = 0.01


def main() -> None:
    folder = Path(sys.argv[1])
    key = make_key(folder)
    ledger = Ledger.create(folder / "ledger", key, public(key), "machine-1")
    gateway = Gateway(
        ledger, Provider.on_this_machine(int(sys.argv[2])), read_key(folder / "provider-key")
    )

    def open_door(cell: str) -> int:
        visitor = Visitor(cell, {names.CELL: cell}, frozenset({MODEL}), lambda *_: None)
        return Listener(
            HOME, 0, LOOPBACK, HOME, lambda c: gateway.serve(visitor, c),
            lambda target, reason: visitor.tried(Source.GATEWAY, target, reason, False),
        ).port

    worst = [0.0]

    def watch() -> None:
        while True:
            start = time.monotonic()
            time.sleep(MOMENT)
            worst[0] = max(worst[0], time.monotonic() - start - MOMENT)

    threading.Thread(target=watch, daemon=True).start()
    print(json.dumps([open_door("cell-1"), open_door("cell-2")]), flush=True)
    sys.stdin.readline()
    memory = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss  # bytes on macOS
    print(json.dumps({"memory": memory, "delay": worst[0]}), flush=True)


main()
