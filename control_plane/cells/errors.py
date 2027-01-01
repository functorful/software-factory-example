"""Why a cell was not started. The reason codes never change meaning.

A cell that cannot start is not a failed attempt of the agent: nothing of the agent ran,
so the task can go back to the queue.
"""

from enum import StrEnum


class CellReason(StrEnum):
    # What a cell is made of
    BASE_CHANGED = "base-changed"
    IMAGE_MISSING = "image-missing"
    IMAGE_CHANGED = "image-changed"
    KERNEL_CHANGED = "kernel-changed"
    RUNTIME_VERSION = "runtime-version"
    RUNTIME_FAILED = "runtime-failed"
    POLICY_INVALID = "policy-invalid"

    # What the control plane sees from outside before the gate opens
    TOO_MANY_CELLS = "too-many-cells"
    NO_FREE_NETWORK = "no-free-network"
    NOT_AS_ASKED = "not-as-asked"
    BRIDGE_OUT_OF_RANGE = "bridge-out-of-range"
    GUARD_MISSING = "guard-missing"
    FIREWALL_RULE_MISSING = "firewall-rule-missing"
    GATEWAY_UNREACHABLE = "gateway-unreachable"


class CellRefusal(Exception):
    """No cell. The reason is fixed, the detail is for a person."""

    def __init__(self, reason: CellReason, detail: str = "") -> None:
        super().__init__(f"{reason}: {detail}" if detail else str(reason))
        self.reason = reason
        self.detail = detail
