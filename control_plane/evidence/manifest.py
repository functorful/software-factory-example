"""The run manifest: what ran, and under which conditions, signed by this machine.

Two barriers keep out records from uncommitted code. The signer refuses to sign one, and
the verifier refuses any manifest that does not say clean.
"""

from collections.abc import Callable, Mapping, Sequence
from datetime import datetime
from enum import StrEnum
from pathlib import Path
from typing import Any, NoReturn

from control_plane.evidence import fields
from control_plane.evidence.canonical import parse_canonical
from control_plane.evidence.errors import Reason, Refusal
from control_plane.evidence.ledger import Kind, Ledger, utc_now, utc_text
from control_plane.evidence.signing import Purpose, seal, unseal
from control_plane.evidence.worktree import (
    Finding,
    TreeState,
    inspect_running_code,
    tree_of_commit,
)

FORMAT = "factory-run-manifest/1"
CLEAN = "clean"
DIRTY = "dirty"


class RunKind(StrEnum):
    RUN = "run"
    EVALUATION = "evaluation"


_name_and_version = fields.record({"name": fields.text, "version": fields.text})
_git_hash = fields.matching(r"[0-9a-f]{40}|[0-9a-f]{64}")

_check_manifest = fields.record(
    {
        "format": fields.one_of([FORMAT]),
        "run_id": fields.run_label,
        "kind": fields.one_of(RunKind),
        "started": fields.utc_time,
        "ended": fields.utc_time,
        "factory_setup": fields.record(
            {
                "commit": _git_hash,
                "tree": _git_hash,
                "state": fields.one_of([CLEAN, DIRTY]),
            }
        ),
        "candidate": fields.or_not_applicable(_name_and_version),
        "sandbox": fields.record(
            {
                "runtime": fields.or_not_applicable(_name_and_version),
                "image_digest": fields.or_not_applicable(
                    fields.matching(r"sha256:[0-9a-f]{64}")
                ),
                "isolation_level": fields.or_not_applicable(fields.text),
                "network_policy_sha256": fields.or_not_applicable(fields.sha256),
            }
        ),
        "models": fields.or_not_applicable(
            fields.list_of(
                fields.record(
                    {
                        "role_class": fields.text,
                        "tier": fields.text,
                        "model": fields.text,
                        "effort": fields.or_not_applicable(fields.text),
                    }
                )
            )
        ),
        "harness": fields.or_not_applicable(_name_and_version),
        "machine_class": fields.text,
        "machine": fields.machine_label,
        "operator": fields.operator_label,
        "results_sha256": fields.sha256,
        "ledger_head": fields.record(
            {
                "ledger": fields.matching(r"[0-9a-f]{32}"),
                "seq": fields.count,
                "hash": fields.sha256,
            }
        ),
    }
)


class Run:
    """A run that has started from a clean commit. Made by start_run."""

    def __init__(
        self,
        ledger: Ledger,
        private_key: Path,
        run_id: str,
        kind: RunKind,
        clock: Callable[[], datetime],
        state: TreeState,
    ) -> None:
        self._ledger = ledger
        self._private_key = private_key
        self._run_id = run_id
        self._kind = kind
        self._clock = clock
        self._state = state
        self._started = utc_text(clock())

    def finish(self, conditions: Mapping[str, Any], results_sha256: str) -> bytes:
        """Signs the manifest and records it in the ledger.

        The conditions are candidate, sandbox, models, harness, machine_class, machine
        and operator. If the code is no longer the clean commit the run started from, or
        a field is missing, the ledger gets a refusal and nothing is signed.
        """
        state = _clean_state(self._ledger, self._run_id)
        if (state.commit, state.tree) != (self._state.commit, self._state.tree):
            _refuse(self._ledger, self._run_id, [Finding(Reason.COMMIT_CHANGED, "")])
        content = {
            **conditions,
            "format": FORMAT,
            "run_id": self._run_id,
            "kind": str(self._kind),
            "started": self._started,
            "ended": utc_text(self._clock()),
            "factory_setup": {
                "commit": state.commit,
                "tree": state.tree,
                "state": CLEAN,
            },
            "results_sha256": results_sha256,
            "ledger_head": self._ledger.head()._asdict(),
        }
        try:
            _check_manifest(content, "manifest")
        except Refusal as refusal:
            _refuse(
                self._ledger, self._run_id, [Finding(refusal.reason, refusal.detail)]
            )
        signed = seal(content, self._private_key, Purpose.RUN_MANIFEST)
        self._ledger.append(Kind.RUN_MANIFEST, {"manifest": parse_canonical(signed)})
        return signed


def start_run(
    ledger: Ledger,
    private_key: Path,
    run_id: str,
    kind: RunKind,
    clock: Callable[[], datetime] = utc_now,
) -> Run:
    """Starts a run, only if the running code is exactly a commit."""
    state = _clean_state(ledger, run_id)
    return Run(ledger, private_key, run_id, kind, clock, state)


def verify_manifest(data: bytes, public_key: Path, repository: Path) -> dict[str, Any]:
    """What the manifest says, only if all of it holds.

    The repository is the factory setup the run should have used, for example a clone.
    """
    content = unseal(data, public_key, Purpose.RUN_MANIFEST)
    _check_manifest(content, "manifest")
    setup = content["factory_setup"]
    if setup["state"] != CLEAN:
        raise Refusal(Reason.TREE_NOT_CLEAN, "the run used uncommitted code")
    if tree_of_commit(repository, setup["commit"]) != setup["tree"]:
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
        {"reason": str(f.reason), **({"path": f.path} if f.path else {})}
        for f in findings
    ]
    ledger.append(Kind.RUN_REFUSED, {"run_id": run_id, "reasons": reasons})
    first = findings[0]
    more = f" and {len(findings) - 1} more" if len(findings) > 1 else ""
    raise Refusal(first.reason, f"{first.path}{more}")
