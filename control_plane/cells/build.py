"""Builds the cell image and loads it into the runtime.

python3 -I -S -B control_plane/cells/build.py          refuses if the digest is not the pinned one
python3 -I -S -B control_plane/cells/build.py --pin    writes the new digest into policy.json

Fetches the pinned base image if it is not on this machine. That is the only download.
"""

import sys
import tempfile
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[2]))

from control_plane.cells import image  # noqa: E402
from control_plane.cells.errors import CellReason, CellRefusal  # noqa: E402
from control_plane.cells.policy import FILE, Policy  # noqa: E402
from control_plane.cells.runtime import Runtime  # noqa: E402

GUEST = Path(__file__).parent / "guest"


def build(policy: Policy, folder: Path, runtime: Runtime = Runtime()) -> image.Image:
    """Writes the image to image.tar in this folder. Loads nothing."""
    base = folder / "base.tar"
    try:
        runtime.save_image(policy.base_reference, base)
    except CellRefusal:
        runtime.pull(policy.base_reference)
        runtime.save_image(policy.base_reference, base)
    return image.build(base, policy.base_manifest, GUEST, folder / "image.tar")


def main(arguments: list[str]) -> int:
    policy, runtime = Policy.read(), Runtime()
    with tempfile.TemporaryDirectory(prefix="cell-image-") as folder:
        built = build(policy, Path(folder), runtime)
        if arguments == ["--pin"]:
            text = FILE.read_text().replace(policy.image_digest, built.digest)
            FILE.write_text(text)
        elif built.digest != policy.image_digest:
            raise CellRefusal(CellReason.IMAGE_CHANGED, f"built {built.digest}")
        runtime.load_image(Path(folder) / "image.tar")
    print(f"loaded {built.reference}, digest {built.digest}")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except CellRefusal as refusal:
        print(f"refused: {refusal}")
        sys.exit(1)
