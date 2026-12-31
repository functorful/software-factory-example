"""Disks that fail, or kill the program, at a chosen step."""

import errno
import os
import signal
from collections.abc import Callable
from enum import StrEnum

from control_plane.evidence.ledger import Disk


class Moment(StrEnum):
    BEFORE = "before"
    HALFWAY = "halfway"  # a write that got half of its data out
    AFTER = "after"


class BadDisk(Disk):
    """Works, except at one step. The first step is number 1."""

    def __init__(self, bad_step: int, moment: Moment) -> None:
        self.bad_step = bad_step
        self.moment = moment
        self.steps = 0

    def go_wrong(self) -> None:
        raise NotImplementedError

    def write(self, file: int, data: bytes) -> None:
        half = data[: len(data) // 2]
        self._step(
            lambda: super(BadDisk, self).write(file, data),
            lambda: super(BadDisk, self).write(file, half),
        )

    def flush(self, file: int) -> None:
        self._step(lambda: super(BadDisk, self).flush(file))

    def rename(self, source, target) -> None:
        self._step(lambda: super(BadDisk, self).rename(source, target))

    def _step(self, work: Callable, half: Callable = lambda: None) -> None:
        self.steps += 1
        bad = self.steps == self.bad_step
        if bad and self.moment == Moment.BEFORE:
            self.go_wrong()
        if bad and self.moment == Moment.HALFWAY:
            half()
            self.go_wrong()
        work()
        if bad and self.moment == Moment.AFTER:
            self.go_wrong()


class KillingDisk(BadDisk):
    def go_wrong(self) -> None:
        os.kill(os.getpid(), signal.SIGKILL)


class FullDisk(BadDisk):
    def go_wrong(self) -> None:
        raise OSError(errno.ENOSPC, os.strerror(errno.ENOSPC))


class FullDiskThatKeepsTheRest(FullDisk):
    """Cannot take back what was written either."""

    def truncate(self, file: int, size: int) -> None:
        self.go_wrong()
