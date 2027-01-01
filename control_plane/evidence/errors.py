"""Why the evidence code refuses something. The reason codes never change meaning."""

from enum import StrEnum


class Reason(StrEnum):
    # Text and values
    NOT_JSON = "not-json"
    NOT_UTF8 = "not-utf8"
    NOT_CANONICAL = "not-canonical"
    DUPLICATE_KEY = "duplicate-key"
    KEY_NOT_ASCII = "key-not-ascii"
    FLOAT = "float"
    INTEGER_TOO_LARGE = "integer-too-large"

    # Keys and signatures
    KEY_UNUSABLE = "key-unusable"
    SIGNATURE_INVALID = "signature-invalid"
    ENVELOPE_INVALID = "envelope-invalid"

    # Fields
    FIELD_MISSING = "field-missing"
    FIELD_UNKNOWN = "field-unknown"
    FIELD_INVALID = "field-invalid"

    # Ledger: where it lies
    LEDGER_MISSING = "ledger-missing"
    LEDGER_EXISTS = "ledger-exists"
    HEAD_MISSING = "head-missing"
    INSIDE_REPOSITORY = "inside-repository"
    OPEN_TO_OTHERS = "open-to-others"
    WRITE_FAILED = "write-failed"
    CANNOT_READ = "cannot-read"

    # Ledger: what it says
    KIND_UNKNOWN = "kind-unknown"
    KIND_RESERVED = "kind-reserved"
    WRONG_NUMBER = "wrong-number"
    LINK_BROKEN = "link-broken"
    HASH_MISMATCH = "hash-mismatch"
    OTHER_LEDGER = "other-ledger"
    CHAIN_CUT = "chain-cut"
    HEAD_MISMATCH = "head-mismatch"
    ENTRIES_AFTER_HEAD = "entries-after-head"
    SET_ASIDE_DAMAGED = "set-aside-damaged"
    OLDER_THAN_KNOWN_HEAD = "older-than-known-head"
    KNOWN_HEAD_MISMATCH = "known-head-mismatch"

    # Code that is not exactly a commit
    NO_REPOSITORY = "no-repository"
    NO_COMMIT = "no-commit"
    UNCOMMITTED_CHANGE = "uncommitted-change"
    UNTRACKED_FILE = "untracked-file"
    IGNORED_CODE = "ignored-code"
    ASSUME_UNCHANGED = "assume-unchanged"
    SKIP_WORKTREE = "skip-worktree"
    CONTENT_DIFFERS = "content-differs"
    CODE_NOT_IN_COMMIT = "code-not-in-commit"
    COMMIT_UNKNOWN = "commit-unknown"
    COMMIT_CHANGED = "commit-changed"
    TREE_NOT_CLEAN = "tree-not-clean"
    TREE_HASH_WRONG = "tree-hash-wrong"

    # Cells of a run
    SANDBOXES_DIFFER = "sandboxes-differ"
    FIREWALL_RULE_MISSING = "firewall-rule-missing"


class Notice(StrEnum):
    """Worth a look, but no reason to refuse."""

    CLOCK_WENT_BACK = "clock-went-back"
    ENTRIES_SET_ASIDE = "entries-set-aside"


NO_ENTRY = -1


class Refusal(Exception):
    """Something was not accepted. The reason is fixed, the detail is for a person."""

    def __init__(
        self, reason: Reason, detail: str = "", entry: int = NO_ENTRY
    ) -> None:
        where = "" if entry == NO_ENTRY else f" at entry {entry}"
        super().__init__(f"{reason}{where}" + (f": {detail}" if detail else ""))
        self.reason = reason
        self.detail = detail
        self.entry = entry
