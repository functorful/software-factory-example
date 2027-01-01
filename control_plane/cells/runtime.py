"""The only file that calls the container command of the runtime."""

import json
import subprocess
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from control_plane.cells.errors import CellReason, CellRefusal

OWN_KERNEL = "container-runtime-linux"  # starts a virtual machine for each cell
_COMMAND = "container"
_SECONDS = 60
_HOME = str(Path.home())


class Runtime:
    """Apple container. Nothing here starts, stops or changes its services."""

    def version(self) -> str:
        """The version of the command, if the services run with the same one."""
        status = self._json("system", "status")
        versions = {status[side]["version"] for side in ("client", "server")}
        return versions.pop() if len(versions) == 1 else " and ".join(sorted(versions))

    def kernel_folder(self) -> Path:
        return Path(self._json("system", "status")["paths"]["appRoot"], "kernels")

    def image_digest(self, reference: str) -> str:
        """The digest of an image that is on this machine. Never looks elsewhere."""
        for image in self._json("image", "list"):
            configuration = image["configuration"]
            if configuration["name"] == reference:
                return configuration["descriptor"]["digest"]
        raise CellRefusal(CellReason.IMAGE_MISSING, reference)

    def pull(self, reference: str) -> None:
        platform = ("--platform", "linux/arm64")
        self._run("image", "pull", "--progress", "none", *platform, reference, seconds=600)

    def save_image(self, reference: str, target: Path) -> None:
        platform = ("--platform", "linux/arm64")
        self._run("image", "save", *platform, "--output", str(target), reference)

    def load_image(self, path: Path) -> None:
        self._run("image", "load", "--input", str(path))

    def delete_image(self, reference: str) -> None:
        self._run("image", "delete", reference)

    def create_network(self, name: str, subnet: str, subnet_v6: str) -> None:
        ranges = ("--subnet", subnet, "--subnet-v6", subnet_v6)
        self._run("network", "create", "--internal", *ranges, name)

    def networks(self) -> dict[str, dict[str, Any]]:
        return {network["id"]: network for network in self._json("network", "list")}

    def delete_network(self, name: str) -> None:
        self._run("network", "delete", name)

    def create_volume(self, name: str, mib: int) -> None:
        self._run("volume", "create", "-s", f"{mib}M", name)

    def volumes(self) -> list[str]:
        return self._run("volume", "list", "--quiet").split()

    def delete_volume(self, name: str) -> None:
        self._run("volume", "delete", name)

    def create_cell(self, arguments: Sequence[str]) -> None:
        self._run("create", *arguments)

    def start_cell(self, name: str) -> subprocess.Popen[bytes]:
        """Starts it, with its input and output tied to this program."""
        return subprocess.Popen(
            [_COMMAND, "start", "--attach", "--interactive", name],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        )

    def run_reader(self, arguments: Sequence[str]) -> subprocess.Popen[bytes]:
        """A cell that only writes to its output. Whoever starts it also deletes it."""
        return subprocess.Popen(
            [_COMMAND, "run", "--progress", "none", *arguments],
            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
        )

    def cells(self) -> dict[str, dict[str, Any]]:
        return {cell["id"]: cell for cell in self._json("list", "--all")}

    def kill(self, name: str) -> None:
        self._run("kill", name)

    def delete_cell(self, name: str) -> None:
        self._run("delete", "--force", name)

    def _json(self, *arguments: str) -> Any:
        return json.loads(self._run(*arguments, "--format", "json"))

    def _run(self, *arguments: str, seconds: float = _SECONDS) -> str:
        what = " ".join(arguments[:2])
        try:
            result = subprocess.run(
                [_COMMAND, *arguments], capture_output=True, text=True, timeout=seconds,
                stdin=subprocess.DEVNULL,
            )
        except (OSError, subprocess.TimeoutExpired) as error:
            reason = type(error).__name__
            raise CellRefusal(CellReason.RUNTIME_FAILED, f"{what}: {reason}") from None
        if result.returncode != 0:
            raise CellRefusal(CellReason.RUNTIME_FAILED, f"{what}: {clean(result.stderr)}")
        return result.stdout


def clean(message: str) -> str:
    """The last line of an error, without the name of the account."""
    lines = [line for line in message.splitlines() if line.strip()] or ["no message"]
    return lines[-1].replace(_HOME, "~")[:300]
