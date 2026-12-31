"""What every cell gets, from one file whose hash goes into the ledger and the manifest."""

import ipaddress
from pathlib import Path
from typing import Any, NamedTuple, Self

from control_plane.cells.errors import CellReason, CellRefusal
from control_plane.evidence import fields
from control_plane.evidence.canonical import digest, parse
from control_plane.evidence.errors import Refusal

FORMAT = "factory-cell-policy/1"
FILE = Path(__file__).parent / "policy.json"

_image = fields.matching(r"sha256:[0-9a-f]{64}")
_some = fields.record
_check = _some(
    {
        "format": fields.one_of([FORMAT]),
        "runtime": _some({"name": fields.text, "version": fields.text}),
        "kernel": _some({"file": fields.matching(r"[\w.-]+"), "sha256": fields.sha256}),
        "base": _some({"reference": fields.text, "manifest": _image}),
        "image_digest": _image,
        "network": _some(
            {
                "subnets": fields.matching(r"[0-9.]+/16"),
                "first_bridge": fields.count,
                "last_bridge": fields.count,
            }
        ),
        "ports": _some(dict.fromkeys(("gateway", "broker", "names"), fields.count)),
        "limits": _some(
            dict.fromkeys(
                ("cells", "memory_mib", "processors", "processes", "open_files",
                 "workspace_mib", "attempts", "seconds"),
                fields.count,
            )
        ),
    }
)


class Limits(NamedTuple):
    cells: int
    memory_mib: int
    processors: int
    processes: int
    open_files: int
    workspace_mib: int
    attempts: int  # so many counted tries stop the cell
    seconds: int


class Ports(NamedTuple):
    gateway: int
    broker: int
    names: int


class Policy(NamedTuple):
    sha256: str
    runtime_name: str
    runtime_version: str
    kernel_file: str
    kernel_sha256: str
    base_reference: str
    base_manifest: str
    image_digest: str
    subnets: tuple[str, ...]  # one of these for each cell
    bridges: range
    ports: Ports
    limits: Limits

    @classmethod
    def read(cls, path: Path = FILE) -> Self:
        try:
            content: dict[str, Any] = parse(path.read_bytes())
            _check(content, "policy")
        except (OSError, Refusal) as error:
            raise CellRefusal(CellReason.POLICY_INVALID, str(error)) from None
        network = content["network"]
        subnets = ipaddress.ip_network(network["subnets"]).subnets(new_prefix=24)
        return cls(
            sha256=digest(content),
            runtime_name=content["runtime"]["name"],
            runtime_version=content["runtime"]["version"],
            kernel_file=content["kernel"]["file"],
            kernel_sha256=content["kernel"]["sha256"],
            base_reference=content["base"]["reference"],
            base_manifest=content["base"]["manifest"],
            image_digest=content["image_digest"],
            subnets=tuple(str(subnet) for subnet in subnets),
            bridges=range(network["first_bridge"], network["last_bridge"] + 1),
            ports=Ports(**content["ports"]),
            limits=Limits(**content["limits"]),
        )
