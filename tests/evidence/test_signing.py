import subprocess

from control_plane.evidence.canonical import canonical, parse
from control_plane.evidence.errors import Reason
from control_plane.evidence.signing import (
    CONTENT,
    SIGNATURE,
    Purpose,
    seal,
    sign,
    unseal,
    verify,
)
from tests.evidence.support import EvidenceTest, make_key, public

DATA = b"what was signed"
CONTENT_VALUE = {"a": 1, "b": "é"}


class SigningTest(EvidenceTest):
    def setUp(self) -> None:
        super().setUp()
        self.key = make_key(self.folder)
        self.other_key = make_key(self.folder, "other")

    def test_good_signature(self):
        signature = sign(DATA, self.key, Purpose.LEDGER_HEAD)
        verify(DATA, signature, public(self.key), Purpose.LEDGER_HEAD)

    def test_changed_data(self):
        signature = sign(DATA, self.key, Purpose.LEDGER_HEAD)
        self.assert_refused(
            Reason.SIGNATURE_INVALID,
            verify, DATA + b" ", signature, public(self.key), Purpose.LEDGER_HEAD,
        )

    def test_other_key(self):
        signature = sign(DATA, self.other_key, Purpose.LEDGER_HEAD)
        self.assert_refused(
            Reason.SIGNATURE_INVALID,
            verify, DATA, signature, public(self.key), Purpose.LEDGER_HEAD,
        )

    def test_other_purpose(self):
        signature = sign(DATA, self.key, Purpose.RUN_MANIFEST)
        self.assert_refused(
            Reason.SIGNATURE_INVALID,
            verify, DATA, signature, public(self.key), Purpose.LEDGER_HEAD,
        )

    def test_text_that_is_no_signature(self):
        for text in ("", "nonsense"):
            with self.subTest(text=text):
                self.assert_refused(
                    Reason.SIGNATURE_INVALID,
                    verify, DATA, text, public(self.key), Purpose.LEDGER_HEAD,
                )

    def test_signing_without_a_usable_key(self):
        missing = self.folder / "missing"
        locked = self.folder / "locked"
        subprocess.run(
            ["ssh-keygen", "-q", "-t", "ed25519", "-N", "passphrase", "-f", locked],
            check=True,
        )
        lone_public_key = self.folder / "lone.pub"
        lone_public_key.write_bytes(public(self.key).read_bytes())
        lone_public_key.chmod(0o600)
        for key in (missing, lone_public_key, locked):
            with self.subTest(key=key.name):
                self.assert_refused(
                    Reason.KEY_UNUSABLE, sign, DATA, key, Purpose.LEDGER_HEAD
                )

    def test_public_key_must_be_one_ed25519_key(self):
        signature = sign(DATA, self.key, Purpose.LEDGER_HEAD)
        good = public(self.key).read_text()
        weak = self.folder / "weak"
        subprocess.run(
            ["ssh-keygen", "-q", "-t", "ecdsa", "-N", "", "-f", weak], check=True
        )
        cases = {
            "missing": None,
            "empty": "",
            "two-keys": good + public(self.other_key).read_text(),
            "private": self.key.read_text(),
            "other-kind": public(weak).read_text(),
        }
        for name, text in cases.items():
            with self.subTest(name):
                path = self.folder / f"{name}.pub"
                if text is not None:
                    path.write_text(text)
                self.assert_refused(
                    Reason.KEY_UNUSABLE,
                    verify, DATA, signature, path, Purpose.LEDGER_HEAD,
                )


class SealTest(EvidenceTest):
    def setUp(self) -> None:
        super().setUp()
        self.key = make_key(self.folder)

    def unseal(self, data: bytes):
        return unseal(data, public(self.key), Purpose.RUN_MANIFEST)

    def test_opens_what_it_sealed(self):
        sealed = seal(CONTENT_VALUE, self.key, Purpose.RUN_MANIFEST)
        self.assertEqual(CONTENT_VALUE, self.unseal(sealed))

    def test_changed_content(self):
        document = parse(seal(CONTENT_VALUE, self.key, Purpose.RUN_MANIFEST))
        document[CONTENT]["a"] = 2
        self.assert_refused(Reason.SIGNATURE_INVALID, self.unseal, canonical(document))

    def test_wrong_shape(self):
        good = parse(seal(CONTENT_VALUE, self.key, Purpose.RUN_MANIFEST))
        cases = [
            [],
            {CONTENT: good[CONTENT]},
            {SIGNATURE: good[SIGNATURE]},
            {**good, "more": 1},
            {**good, SIGNATURE: 1},
            {**good, CONTENT: "text"},
        ]
        for document in cases:
            with self.subTest(document=str(document)[:40]):
                self.assert_refused(
                    Reason.ENVELOPE_INVALID, self.unseal, canonical(document)
                )
