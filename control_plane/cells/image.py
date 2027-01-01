"""Writes the image of a cell. The same input always gives the same bytes.

It takes a base image apart, leaves out what a cell must not have, adds the files of the
guest and writes one layer. The layer is not compressed, because another version of the
compressor would give other bytes.
"""

import hashlib
import io
import json
import re
import tarfile
from pathlib import Path
from typing import Any, NamedTuple

from control_plane.cells.errors import CellReason, CellRefusal
from control_plane.evidence.canonical import canonical

GUEST_FOLDER = "factory"
GUARD_USER = 999
AGENT_USER = 1000

# A reference under .invalid can never be looked up, so the runtime cannot fetch another
# image under this name.
NAME = "factory.invalid/cell"

_LEFT_OUT = re.compile(
    r"(usr/)?s?bin/(apt|dpkg|debconf|deb-|dselect|update-alternatives)[^/]*"
    r"|(etc|usr/lib|usr/libexec|usr/share|var/lib|var/cache)/(apt|dpkg|debconf)(/.*)?"
    r"|usr/local/bin/(pip|idle|pydoc)[^/]*"
    r"|usr/local/lib/python[0-9.]+/(ensurepip|idlelib|test|site-packages)/.*"
)
_USERS = {
    "etc/passwd": f"guard:x:{GUARD_USER}:{GUARD_USER}::/:/usr/sbin/nologin\n"
    f"agent:x:{AGENT_USER}:{AGENT_USER}::/workspace:/bin/sh\n",
    "etc/group": f"guard:x:{GUARD_USER}:\nagent:x:{AGENT_USER}:\n",
}
_FOLDERS = ("workspace", "scratch", GUEST_FOLDER)
_WHITEOUT = ".wh."
_CLEARED = ".wh..wh..opq"
_MORE_RIGHTS = 0o6000


class Image(NamedTuple):
    """What names an image: its manifest's hash, and a reference to load it under."""

    digest: str
    reference: str


class _File(NamedTuple):
    member: tarfile.TarInfo
    data: bytes


def build(base: Path, base_manifest: str, guest: Path, target: Path) -> Image:
    """Writes the image archive. The base must be exactly the one with this digest."""
    files = _flatten(_layers(base, base_manifest))
    for name in _FOLDERS:
        files[name] = _File(_member(name, tarfile.DIRTYPE, 0o755), b"")
    for name, lines in _USERS.items():
        old = files[name]
        files[name] = _File(old.member, old.data + lines.encode("ascii"))
    for path in sorted(guest.glob("*.py")):
        name = f"{GUEST_FOLDER}/{path.name}"
        files[name] = _File(_member(name, tarfile.REGTYPE, 0o444), path.read_bytes())
    return _write(_layer(files), target)


def _layers(base: Path, manifest_digest: str) -> list[bytes]:
    with tarfile.open(base) as archive:
        manifest = json.loads(_blob(archive, manifest_digest))
        _blob(archive, manifest["config"]["digest"])
        return [_blob(archive, layer["digest"]) for layer in manifest["layers"]]


def _blob(archive: tarfile.TarFile, digest: str) -> bytes:
    path = "blobs/" + digest.replace(":", "/")
    for name in (path, "./" + path):
        try:
            file = archive.extractfile(name)
        except KeyError:
            continue
        data = file.read() if file else b""
        if digest == _digest(data):
            return data
        raise CellRefusal(CellReason.BASE_CHANGED, f"{digest} has other content")
    raise CellRefusal(CellReason.BASE_CHANGED, f"{digest} is missing")


def _flatten(layers: list[bytes]) -> dict[str, _File]:
    """The files that are left when each layer is laid over the ones before."""
    files: dict[str, _File] = {}
    for data in layers:
        below = dict(files)
        with tarfile.open(fileobj=io.BytesIO(data)) as archive:
            for member in archive:
                name = member.name.removeprefix("./").strip("/")
                folder, _, last = name.rpartition("/")
                if last == _CLEARED:
                    _remove_inside(files, below, folder)
                elif last.startswith(_WHITEOUT):
                    gone = f"{folder}/{last.removeprefix(_WHITEOUT)}".strip("/")
                    files.pop(gone, None)
                    _remove_inside(files, below, gone)
                elif name and not member.isdev():
                    files[name] = _read(archive, member, name, files)
    return {name: f for name, f in files.items() if not _LEFT_OUT.fullmatch(name)}


def _remove_inside(files: dict[str, _File], below: dict[str, _File], name: str) -> None:
    """Takes away what earlier layers put there, and nothing of the present one."""
    for path in [p for p in files if p.startswith(name + "/")]:
        if files[path] is below.get(path):
            del files[path]


def _read(
    archive: tarfile.TarFile, member: tarfile.TarInfo, name: str, files: dict[str, _File]
) -> _File:
    if member.islnk():
        target = files[member.linkname.removeprefix("./").strip("/")]
        copy = _member(name, tarfile.REGTYPE, target.member.mode)
        copy.uid, copy.gid = target.member.uid, target.member.gid
        return _File(copy, target.data)
    kind = tarfile.REGTYPE if member.isreg() else member.type
    clean = _member(name, kind, member.mode & ~_MORE_RIGHTS)
    clean.uid, clean.gid, clean.linkname = member.uid, member.gid, member.linkname
    file = archive.extractfile(member) if member.isreg() else None
    return _File(clean, file.read() if file else b"")


def _member(name: str, kind: bytes, mode: int) -> tarfile.TarInfo:
    """Without times, names of users or extended attributes."""
    member = tarfile.TarInfo(name)
    member.type, member.mode = kind, mode
    return member


def _layer(files: dict[str, _File]) -> bytes:
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w", format=tarfile.PAX_FORMAT) as archive:
        for name in sorted(files):
            member, data = files[name]
            member.size = len(data)
            archive.addfile(member, io.BytesIO(data))
    return buffer.getvalue()


def _write(layer: bytes, target: Path) -> Image:
    media = "application/vnd.oci.image."
    platform = {"architecture": "arm64", "os": "linux", "variant": "v8"}
    config = canonical(
        {
            **platform,
            "created": "1970-01-01T00:00:00Z",
            "config": {
                "Env": ["PATH=/usr/local/bin:/usr/bin:/bin", "LANG=C.UTF-8"],
                "Cmd": ["false"],  # a cell always names its program
                "WorkingDir": "/",
            },
            "rootfs": {"type": "layers", "diff_ids": [_digest(layer)]},
        }
    )
    manifest = canonical(
        {
            "schemaVersion": 2,
            "mediaType": media + "manifest.v1+json",
            "config": _part(config, media + "config.v1+json"),
            "layers": [_part(layer, media + "layer.v1.tar")],
        }
    )
    # The runtime names an image by the hash of a list of manifests.
    listed = canonical(
        {
            "schemaVersion": 2,
            "mediaType": media + "index.v1+json",
            "manifests": [
                {**_part(manifest, media + "manifest.v1+json"), "platform": platform}
            ],
        }
    )
    result = Image(_digest(listed), f"{NAME}:{_digest(listed)[7:19]}")
    names = ("org.opencontainers.image.ref.name", "io.containerd.image.name",
             "com.apple.containerization.image.name")
    index = canonical(
        {
            "schemaVersion": 2,
            "mediaType": media + "index.v1+json",
            "manifests": [
                {
                    **_part(listed, media + "index.v1+json"),
                    "annotations": dict.fromkeys(names, result.reference),
                }
            ],
        }
    )
    contents = {"oci-layout": canonical({"imageLayoutVersion": "1.0.0"})}
    contents["index.json"] = index
    for blob in (config, layer, manifest, listed):
        contents["blobs/" + _digest(blob).replace(":", "/")] = blob
    with tarfile.open(target, "w", format=tarfile.PAX_FORMAT) as archive:
        for name in sorted(contents):
            member = _member(name, tarfile.REGTYPE, 0o644)
            member.size = len(contents[name])
            archive.addfile(member, io.BytesIO(contents[name]))
    return result


def _part(data: bytes, media_type: str) -> dict[str, Any]:
    return {"mediaType": media_type, "digest": _digest(data), "size": len(data)}


def _digest(data: bytes) -> str:
    return "sha256:" + hashlib.sha256(data).hexdigest()
