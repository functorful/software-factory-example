"""The run manifest: what ran, and under which conditions, signed by this machine.

Two barriers keep out records from uncommitted code. The signer refuses to sign one, and
the verifier refuses any manifest that does not say clean.
"""

from collections.abc import Callable, Mapping, Sequence
from datetime import datetime
from enum import StrEnum
from pathlib import Path
from typing import Any, NoReturn

from control_plane.evidence import fields, names
from control_plane.evidence.canonical import parse_canonical
from control_plane.evidence.errors import Reason, Refusal
from control_plane.evidence.ledger import (
    FirewallRule,
    Kind,
    Ledger,
    utc_now,
    utc_text,
)
from control_plane.evidence.signing import Purpose, unseal
from control_plane.evidence.worktree import (
    Finding,
    TreeState,
    inspect_running_code,
    tree_of_commit,
)

FORMAT = "factory-run-manifest/1"
CLEAN = "clean"
DIRTY = "dirty"
# What a manifest says about the cells of a run. The entry of each cell has the same fields.
SANDBOX = (
    names.RUNTIME,
    names.IMAGE_DIGEST,
    names.ISOLATION_LEVEL,
    names.NETWORK_POLICY_SHA256,
)
NO_CELL = "no cell started in this run"


class RunKind(StrEnum):
    RUN = "run"
    EVALUATION = "evaluation"


_name_and_version = fields.record({names.NAME: fields.text, names.VERSION: fields.text})
_git_hash = fields.matching(r"[0-9a-f]{40}|[0-9a-f]{64}")

_check_manifest = fields.record(
    {
        names.FORMAT: fields.one_of([FORMAT]),
        names.RUN_ID: fields.run_label,
        names.KIND: fields.one_of(RunKind),
        names.STARTED: fields.utc_time,
        names.ENDED: fields.utc_time,
        names.FACTORY_SETUP: fields.record(
            {
                names.COMMIT: _git_hash,
                names.TREE: _git_hash,
                names.STATE: fields.one_of([CLEAN, DIRTY]),
            }
        ),
        names.CANDIDATE: fields.or_not_applicable(_name_and_version),
        names.SANDBOX: fields.record(
            {
                names.RUNTIME: fields.or_not_applicable(_name_and_version),
                names.IMAGE_DIGEST: fields.or_not_applicable(
                    fields.matching(r"sha256:[0-9a-f]{64}")
                ),
                names.ISOLATION_LEVEL: fields.or_not_applicable(fields.text),
                names.NETWORK_POLICY_SHA256: fields.or_not_applicable(fields.sha256),
            }
        ),
        names.MODELS: fields.or_not_applicable(
            fields.list_of(
                fields.record(
                    {
                        names.ROLE_CLASS: fields.text,
                        names.TIER: fields.text,
                        names.MODEL: fields.text,
                        names.EFFORT: fields.or_not_applicable(fields.text),
                    }
                )
            )
        ),
        names.HARNESS: fields.or_not_applicable(_name_and_version),
        names.MACHINE_CLASS: fields.text,
        names.MACHINE: fields.machine_label,
        names.OPERATOR: fields.operator_label,
        names.RESULTS_SHA256: fields.sha256,
        names.LEDGER_HEAD: fields.record(
            {
                names.LEDGER: fields.matching(r"[0-9a-f]{32}"),
                names.SEQ: fields.count,
                names.HASH: fields.sha256,
            }
        ),
    }
)


class Run:
    """A run that has started from a clean commit. Made by start_run."""

    def __init__(
        self,
        ledger: Ledger,
        run_id: str,
        kind: RunKind,
        clock: Callable[[], datetime],
        state: TreeState,
    ) -> None:
        self._ledger = ledger
        self._run_id = run_id
        self._kind = kind
        self._clock = clock
        self._state = state
        self._started = utc_text(clock())
        self._before = ledger.head().seq

    def finish(self, conditions: Mapping[str, Any], results_sha256: str) -> bytes:
        """Signs the manifest and records it in the ledger.

        The conditions are candidate, models, harness, machine_class, machine and
        operator. The sandbox comes from the ledger. If the code is no longer the clean
        commit the run started from, a field is missing, or the cells had not all the
        same sandbox, the ledger gets a refusal and nothing is signed.
        """
        state = _clean_state(self._ledger, self._run_id)
        if (state.commit, state.tree) != (self._state.commit, self._state.tree):
            _refuse(self._ledger, self._run_id, [Finding(Reason.COMMIT_CHANGED, "")])
        if names.SANDBOX in conditions:
            finding = Finding(Reason.FIELD_UNKNOWN, names.SANDBOX)
            _refuse(self._ledger, self._run_id, [finding])
        last, *new = self._ledger.entries(self._before)
        last = new[-1] if new else last
        content = {
            **conditions,
            names.FORMAT: FORMAT,
            names.RUN_ID: self._run_id,
            names.KIND: str(self._kind),
            names.STARTED: self._started,
            names.ENDED: utc_text(self._clock()),
            names.FACTORY_SETUP: {
                names.COMMIT: state.commit,
                names.TREE: state.tree,
                names.STATE: CLEAN,
            },
            names.SANDBOX: self._sandbox(new),
            names.RESULTS_SHA256: results_sha256,
            names.LEDGER_HEAD: {n: last[n] for n in (names.LEDGER, names.SEQ, names.HASH)},
        }
        try:
            _check_manifest(content, "manifest")
        except Refusal as refusal:
            _refuse(
                self._ledger, self._run_id, [Finding(refusal.reason, refusal.detail)]
            )
        signed = self._ledger.sign(content, Purpose.RUN_MANIFEST)
        self._ledger.append(Kind.RUN_MANIFEST, {names.MANIFEST: parse_canonical(signed)})
        return signed

    def _sandbox(self, entries: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
        """What the cells of this run had in common, which must be all of it.

        A cell that does not say whose it is counts too, so that none is left out.
        """
        cells = [
            entry[names.BODY]
            for entry in entries
            if entry[names.KIND] == Kind.CELL_STARTED
            and entry[names.ATTRIBUTION].get(names.RUN_ID, self._run_id) == self._run_id
        ]
        if not cells:
            return {name: {fields.NOT_APPLICABLE: NO_CELL} for name in SANDBOX}
        if any(cell[names.FIREWALL_RULE] != FirewallRule.VERIFIED for cell in cells):
            _refuse(self._ledger, self._run_id, [Finding(Reason.FIREWALL_RULE_MISSING, "")])
        first, *others = [{name: cell[name] for name in SANDBOX} for cell in cells]
        if any(other != first for other in others):
            _refuse(self._ledger, self._run_id, [Finding(Reason.SANDBOXES_DIFFER, "")])
        return first


def start_run(
    ledger: Ledger,
    run_id: str,
    kind: RunKind,
    clock: Callable[[], datetime] = utc_now,
) -> Run:
    """Starts a run, only if the running code is exactly a commit.

    The manifest is signed with the key of the ledger.
    """
    fields.run_label(run_id, names.RUN_ID)  # the ledger could not record a refusal of it
    state = _clean_state(ledger, run_id)
    return Run(ledger, run_id, kind, clock, state)


def verify_manifest(data: bytes, public_key: Path, repository: Path) -> dict[str, Any]:
    """What the manifest says, only if all of it holds.

    The repository is the factory setup the run should have used, for example a clone.
    """
    content = unseal(data, public_key, Purpose.RUN_MANIFEST)
    _check_manifest(content, "manifest")
    setup = content[names.FACTORY_SETUP]
    if setup[names.STATE] != CLEAN:
        raise Refusal(Reason.TREE_NOT_CLEAN, "the run used uncommitted code")
    if tree_of_commit(repository, setup[names.COMMIT]) != setup[names.TREE]:
        raise Refusal(Reason.TREE_HASH_WRONG, "the commit holds other files")
    return content


def _clean_state(ledger: Ledger, run_id: str) -> TreeState:
    try:
        state = inspect_running_code()
    except Refusal as refusal:
        _refuse(ledger, run_id, [Finding(refusal.reason, "")])
        raise
    if not state.clean:
        _refuse(ledger, run_id, state.findings)
    return state


def _refuse(ledger: Ledger, run_id: str, findings: Sequence[Finding]) -> NoReturn:
    """Records why, then raises the first reason."""
    reasons = [
        {names.REASON: str(f.reason), **({names.PATH: f.path} if f.path else {})}
        for f in findings
    ]
    ledger.append(Kind.RUN_REFUSED, {names.RUN_ID: run_id, names.REASONS: reasons})
    first = findings[0]
    more = f" and {len(findings) - 1} more" if len(findings) > 1 else ""
    raise Refusal(first.reason, f"{first.path}{more}")
