import hashlib
import io
import json
import tarfile
import tempfile
import unittest
from pathlib import Path

from control_plane.cells import image
from control_plane.cells.errors import CellReason, CellRefusal

BASE_NAME = "test-base"
SETUID = 0o4755
AGENT_FILE = "usr/bin/tool"
OVERWRITTEN = "etc/version"
REMOVED_LATER = "opt/removed"
IN_CLEARED_FOLDER = "opt/cleared/old"
GUEST_FILE = "init.py"


def layer(files: dict[str, bytes], modes: dict[str, int] = {}, time: int = 0) -> bytes:
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w:gz") as archive:
        for name, data in files.items():
            info = tarfile.TarInfo(name)
            info.size, info.mode, info.mtime = len(data), modes.get(name, 0o644), time
            info.pax_headers = {"SCHILY.xattr.security.capability": "x"}
            archive.addfile(info, io.BytesIO(data))
        link = tarfile.TarInfo("usr/bin/link")
        link.type, link.linkname = tarfile.SYMTYPE, "tool"
        archive.addfile(link)
        hard = tarfile.TarInfo("usr/bin/hard")
        if AGENT_FILE in files:
            hard.type, hard.linkname = tarfile.LNKTYPE, AGENT_FILE
            archive.addfile(hard)
    return buffer.getvalue()


class Base:
    """A small base image with two layers, packed the way the runtime saves one."""

    def __init__(self, time: int = 0) -> None:
        self.blobs: dict[str, bytes] = {}
        first = layer(
            {
                AGENT_FILE: b"tool",
                OVERWRITTEN: b"1",
                REMOVED_LATER: b"x",
                IN_CLEARED_FOLDER: b"x",
                "usr/bin/apt-get": b"x",
                "var/lib/dpkg/status": b"x",
                "etc/passwd": b"root:x:0:0:root:/root:/bin/sh\n",
                "etc/group": b"root:x:0:\n",
            },
            {AGENT_FILE: SETUID},
            time,
        )
        second = layer(
            {
                OVERWRITTEN: b"2",
                "opt/.wh.removed": b"",
                "opt/cleared/.wh..wh..opq": b"",
                "opt/cleared/new": b"y",
            },
            time=time,
        )
        config = self.add(b"{}")
        layers = [self.add(first), self.add(second)]
        manifest = {"config": config, "layers": layers}
        self.manifest = self.add(json.dumps(manifest).encode())["digest"]

    def add(self, data: bytes) -> dict[str, str]:
        digest = "sha256:" + hashlib.sha256(data).hexdigest()
        self.blobs[digest] = data
        return {"digest": digest}

    def save(self, path: Path) -> Path:
        with tarfile.open(path, "w") as archive:
            for digest, data in self.blobs.items():
                info = tarfile.TarInfo("blobs/" + digest.replace(":", "/"))
                info.size = len(data)
                archive.addfile(info, io.BytesIO(data))
        return path


class ImageTest(unittest.TestCase):
    def setUp(self) -> None:
        place = tempfile.TemporaryDirectory(prefix="image-test-")
        self.addCleanup(place.cleanup)
        self.folder = Path(place.name)
        self.guest = self.folder / "guest"
        self.guest.mkdir()
        (self.guest / GUEST_FILE).write_text("print('guest')\n")
        self.base = Base()

    def build(self, base: Base, name: str = "image.tar") -> image.Image:
        saved = base.save(self.folder / "base.tar")
        return image.build(saved, base.manifest, self.guest, self.folder / name)

    def files(self) -> dict[str, tarfile.TarInfo]:
        self.build(self.base)
        with tarfile.open(self.folder / "image.tar") as archive:
            blobs = {m.name: archive.extractfile(m).read() for m in archive if m.isfile()}
        self.layer = next(
            data for name, data in blobs.items() if data[257:262] == b"ustar"
        )
        with tarfile.open(fileobj=io.BytesIO(self.layer)) as files:
            return {member.name: member for member in files}

    def content(self, name: str) -> bytes:
        with tarfile.open(fileobj=io.BytesIO(self.layer)) as files:
            return files.extractfile(name).read()

    def test_same_bytes_twice(self):
        first = self.build(self.base, "one.tar")
        (self.guest / GUEST_FILE).touch()
        second = self.build(self.base, "two.tar")
        self.assertEqual(first, second)
        self.assertEqual(
            (self.folder / "one.tar").read_bytes(), (self.folder / "two.tar").read_bytes()
        )

    def test_times_in_the_base_do_not_matter_to_the_layer(self):
        one, other = self.build(self.base), self.build(Base(time=99))
        self.assertEqual(one.digest, other.digest)

    def test_other_guest_files_give_another_digest(self):
        first = self.build(self.base)
        (self.guest / GUEST_FILE).write_text("print('other')\n")
        self.assertNotEqual(first.digest, self.build(self.base).digest)

    def test_later_layers_win(self):
        names = self.files()
        self.assertEqual(b"2", self.content(OVERWRITTEN))
        self.assertNotIn(REMOVED_LATER, names)
        self.assertNotIn(IN_CLEARED_FOLDER, names)
        self.assertIn("opt/cleared/new", names)

    def test_nothing_gives_more_rights(self):
        for name, member in self.files().items():
            self.assertEqual(0, member.mode & 0o6000, name)
            self.assertEqual({}, member.pax_headers, name)

    def test_no_package_manager(self):
        names = self.files()
        self.assertNotIn("usr/bin/apt-get", names)
        self.assertFalse([name for name in names if "dpkg" in name])

    def test_hard_link_becomes_a_file(self):
        self.assertTrue(self.files()["usr/bin/hard"].isreg())
        self.assertEqual(b"tool", self.content("usr/bin/hard"))

    def test_guest_files_belong_to_root_and_are_read_only(self):
        member = self.files()[f"factory/{GUEST_FILE}"]
        self.assertEqual((0, 0, 0o444), (member.uid, member.gid, member.mode))

    def test_has_the_users_of_a_cell(self):
        self.files()
        users = self.content("etc/passwd").decode()
        self.assertIn(f"agent:x:{image.AGENT_USER}:{image.AGENT_USER}:", users)
        self.assertIn(f"guard:x:{image.GUARD_USER}:{image.GUARD_USER}:", users)

    def test_refuses_a_changed_base(self):
        digest = next(iter(self.base.blobs))
        for digest in list(self.base.blobs):
            good = self.base.blobs[digest]
            self.base.blobs[digest] = good + b" "
            with self.assertRaises(CellRefusal) as caught:
                self.build(self.base)
            self.assertEqual(CellReason.BASE_CHANGED, caught.exception.reason)
            self.base.blobs[digest] = good

    def test_refuses_a_base_with_a_part_missing(self):
        del self.base.blobs[self.base.manifest]
        with self.assertRaises(CellRefusal) as caught:
            self.build(self.base)
        self.assertEqual(CellReason.BASE_CHANGED, caught.exception.reason)
