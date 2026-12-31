"""Signs and verifies with ssh-keygen and an Ed25519 key.

A signature carries a purpose, so one made for a ledger head never counts for a manifest.
"""

import os
import re
import subprocess
import tempfile
from enum import StrEnum
from pathlib import Path
from typing import Any

from control_plane.evidence.canonical import canonical, parse_canonical
from control_plane.evidence.errors import Reason, Refusal

CONTENT = "content"
SIGNATURE = "signature"

_SIGNER = "evidence"
_PUBLIC_KEY = re.compile(r"(ssh-ed25519 [A-Za-z0-9+/]+=*)( [^\n]*)?\n?")


class Purpose(StrEnum):
    LEDGER_HEAD = "factory-ledger-head"
    RUN_MANIFEST = "factory-run-manifest"


def sign(data: bytes, private_key: Path, purpose: Purpose) -> str:
    """The signature as text. Never asks for a passphrase, never uses a key agent."""
    if not private_key.is_file():
        raise Refusal(Reason.KEY_UNUSABLE, "no private key at the given path")
    result = _ssh_keygen(["-Y", "sign", "-f", str(private_key), "-n", purpose], data)
    if result.returncode != 0:
        raise Refusal(Reason.KEY_UNUSABLE, "ssh-keygen could not sign with this key")
    return result.stdout.decode("ascii")


def verify(data: bytes, signature: str, public_key: Path, purpose: Purpose) -> None:
    """Returns only if this key signed exactly this data for this purpose."""
    key = _read_public_key(public_key)
    with tempfile.TemporaryDirectory(prefix="evidence-") as folder:
        signers = Path(folder, "signers")
        signers.write_text(f'{_SIGNER} namespaces="{purpose}" {key}\n')
        signature_file = Path(folder, "signature")
        signature_file.write_bytes(signature.encode("utf-8"))
        result = _ssh_keygen(
            ["-Y", "verify", "-f", str(signers), "-I", _SIGNER, "-n", purpose,
             "-s", str(signature_file)],
            data,
        )
    if result.returncode != 0:
        raise Refusal(Reason.SIGNATURE_INVALID, f"not signed by this key as {purpose}")


def seal(content: dict[str, Any], private_key: Path, purpose: Purpose) -> bytes:
    """Canonical JSON that holds the content and its signature."""
    signature = sign(canonical(content), private_key, purpose)
    return canonical({CONTENT: content, SIGNATURE: signature})


def unseal(data: bytes, public_key: Path, purpose: Purpose) -> dict[str, Any]:
    """The content, only if its signature is good."""
    document = parse_canonical(data)
    if (
        not isinstance(document, dict)
        or set(document) != {CONTENT, SIGNATURE}
        or not isinstance(document[CONTENT], dict)
        or not isinstance(document[SIGNATURE], str)
    ):
        raise Refusal(Reason.ENVELOPE_INVALID, "expected content and signature")
    content = document[CONTENT]
    verify(canonical(content), document[SIGNATURE], public_key, purpose)
    return content


def _read_public_key(path: Path) -> str:
    try:
        text = path.read_text("ascii")
    except (OSError, UnicodeDecodeError):
        raise Refusal(Reason.KEY_UNUSABLE, "cannot read the public key") from None
    match = _PUBLIC_KEY.fullmatch(text)
    if not match:
        raise Refusal(Reason.KEY_UNUSABLE, "expected one Ed25519 public key")
    return match[1]


def _ssh_keygen(arguments: list[str], data: bytes) -> subprocess.CompletedProcess:
    environment = {k: v for k, v in os.environ.items() if not k.startswith("SSH_")}
    environment["SSH_ASKPASS_REQUIRE"] = "never"
    return subprocess.run(
        ["ssh-keygen", *arguments],
        input=data,
        capture_output=True,
        env=environment,
        start_new_session=True,  # without a terminal it cannot ask anything
    )
