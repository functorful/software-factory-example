"""Checks ledgers and manifests from the command line.

python3 -I -S -B control_plane/evidence/cli.py --help

Exit code 0: accepted. 1: refused, with the reason. 2: wrong use.
"""

import argparse
import re
import sys
from pathlib import Path

# Last in the list, so nothing in the repository can take the place of Python's own code.
sys.path.append(str(Path(__file__).resolve().parents[2]))

from control_plane.evidence import names  # noqa: E402
from control_plane.evidence.errors import Reason, Refusal  # noqa: E402
from control_plane.evidence.ledger import (  # noqa: E402
    KnownHead,
    read_head,
    verify_ledger,
)
from control_plane.evidence.manifest import verify_manifest  # noqa: E402

ACCEPTED = 0
REFUSED = 1
WRONG_USE = 2

_KNOWN_HEAD = re.compile(r"([0-9]{1,15}):([0-9a-f]{64})")


def main(arguments: list[str]) -> int:
    options = _parser().parse_args(arguments)
    try:
        lines = options.command(options)
    except Refusal as refusal:
        _print(f"refused: {refusal}")
        return REFUSED
    except OSError as error:
        _print(f"refused: {Refusal(Reason.CANNOT_READ, error.strerror or 'unknown')}")
        return REFUSED
    for line in lines:
        _print(line)
    return ACCEPTED


def _verify_ledger(options: argparse.Namespace) -> list[str]:
    report = verify_ledger(options.ledger, options.public_key, options.known_head)
    head = report.head
    return [
        f"accepted: {head.seq + 1} entries, head {head.seq}:{head.hash}",
        *(f"notice: {notice} at entry {entry}" for entry, notice in report.notices),
    ]


def _verify_manifest(options: argparse.Namespace) -> list[str]:
    content = verify_manifest(
        options.manifest.read_bytes(), options.public_key, options.repository
    )
    commit = content[names.FACTORY_SETUP][names.COMMIT]
    return [f"accepted: {content[names.RUN_ID]}, from clean commit {commit}"]


def _show_head(options: argparse.Namespace) -> list[str]:
    head = read_head(options.ledger, options.public_key)
    return [f"{head.seq}:{head.hash}"]


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="evidence", allow_abbrev=False)
    commands = parser.add_subparsers(required=True, metavar="COMMAND")

    ledger = commands.add_parser("verify-ledger", help="check every entry of a ledger")
    ledger.add_argument("--ledger", type=Path, required=True, metavar="FOLDER")
    ledger.add_argument(
        "--known-head", type=_known_head, action="append", default=[],
        metavar="SEQ:HASH", help="a head recorded elsewhere. Can be repeated",
    )
    ledger.set_defaults(command=_verify_ledger)

    manifest = commands.add_parser("verify-manifest", help="check a run manifest")
    manifest.add_argument("--manifest", type=_file, required=True, metavar="FILE")
    manifest.add_argument(
        "--repository", type=Path, required=True, metavar="FOLDER",
        help="a clone of the factory setup the run should have used",
    )
    manifest.set_defaults(command=_verify_manifest)

    head = commands.add_parser("show-head", help="print the signed head as SEQ:HASH")
    head.add_argument("--ledger", type=Path, required=True, metavar="FOLDER")
    head.set_defaults(command=_show_head)

    for command in (ledger, manifest, head):
        command.add_argument("--public-key", type=_file, required=True, metavar="FILE")
    return parser


def _file(text: str) -> Path:
    path = Path(text)
    if not path.is_file():
        raise argparse.ArgumentTypeError("no such file")
    return path


def _known_head(text: str) -> KnownHead:
    match = _KNOWN_HEAD.fullmatch(text)
    if not match:
        raise argparse.ArgumentTypeError("expected SEQ:HASH")
    return KnownHead(int(match[1]), match[2])


def _print(line: str) -> None:
    """Text from a hostile file must not be able to steer the terminal."""
    print("".join(c if c.isprintable() else "?" for c in line))


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
