"""The calls that the kernel refused to the agent, read from the kernel's own log.

The kernel writes about ten lines in five seconds and drops the rest. That is enough for a
cell that is stopped after three.
"""

import os
import re

from confine import CALL_NAMES
from netfilter import Attempt

_KERNEL_LOG = "/dev/kmsg"
_ONLY_OWNER = 0o600
_REFUSED = re.compile(rb"audit: type=1326 .*\bsyscall=(\d+)\b")


class Refusals:
    def __init__(self) -> None:
        self._file = os.open(_KERNEL_LOG, os.O_RDONLY | os.O_NONBLOCK)
        os.lseek(self._file, 0, os.SEEK_END)
        os.chmod(_KERNEL_LOG, _ONLY_OWNER)  # it tells about the machine

    def fileno(self) -> int:
        return self._file

    def read(self) -> tuple[list[Attempt], bool]:
        """New refusals, and whether some were lost because there were too many."""
        attempts, lost = [], False
        while True:
            try:
                line = os.read(self._file, 8192)
            except BlockingIOError:
                return attempts, lost
            except BrokenPipeError:  # overwritten before it was read
                lost = True
                continue
            match = _REFUSED.search(line)
            # The newer clone is refused to every program, and is no try.
            if match and int(match[1]) in CALL_NAMES:
                attempts.append(Attempt("call", CALL_NAMES[int(match[1])], 0))
            lost = lost or b"callbacks suppressed" in line
