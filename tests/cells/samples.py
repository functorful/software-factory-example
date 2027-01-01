"""One entry body of each kind that step 2.2 adds, with every optional field."""

from typing import Any

from control_plane.evidence import names
from control_plane.evidence.canonical import digest
from control_plane.evidence.ledger import (
    CallStatus,
    CountsAs,
    FirewallRule,
    IsolationLevel,
    Kind,
    RequestStatus,
    Source,
    StopReason,
)

CELL_BODIES: dict[str, dict[str, Any]] = {
    Kind.CELL_STARTED: {
        names.RUNTIME: {names.NAME: "a-runtime", names.VERSION: "1.0"},
        names.ISOLATION_LEVEL: str(IsolationLevel.KERNEL_PER_CELL),
        names.KERNEL_SHA256: digest("kernel"),
        names.IMAGE_DIGEST: "sha256:" + digest("image"),
        names.NETWORK_POLICY_SHA256: digest("policy"),
        names.SUBNET: "192.0.2.0/24",
        names.BRIDGE: "bridge100",
        names.FIREWALL_RULE: str(FirewallRule.VERIFIED),
    },
    Kind.CELL_REFUSED: {names.REASON: "image-missing", names.DETAIL: "a detail"},
    Kind.CELL_STOPPED: {
        names.REASON: str(StopReason.AGENT_ENDED),
        names.EXIT_CODE: 0,
        names.ATTEMPTS: 3,
        names.LOST: False,
        names.TARGETS: [
            {
                names.SOURCE: str(Source.GUARD),
                names.TARGET: "tcp 192.0.2.1:443",
                names.COUNT: 3,
            }
        ],
        names.WORKSPACE: {
            names.SHA256: digest("workspace"),
            names.BYTES: 1,
            names.COUNTS_AS: str(CountsAs.OUTPUT),
        },
    },
    Kind.CELL_ATTEMPT: {
        names.SOURCE: str(Source.GATEWAY),
        names.TARGET: "GET /",
        names.COUNTED: True,
        names.REASON: "path-not-allowed",
    },
    Kind.MODEL_CALL: {
        names.STATUS: str(CallStatus.ENDED),
        names.STREAM: True,
        names.CELL_GONE: False,
        names.USAGE: {"input_tokens": 1},
        names.REASON: "provider-tool-used",
        names.REMOVED_TOOLS: ["web_search_20250305"],
        names.PROVIDER_STATUS: 200,
    },
    Kind.RESOURCE_REQUEST: {
        names.STATUS: str(RequestStatus.SERVED),
        names.REQUEST_KIND: "test-text",
        names.NAME: "a-text",
        names.REASON: "not-in-catalog",
        names.SHA256: digest("text"),
        names.BYTES: 1,
        names.PURPOSE: "a purpose",
        names.DETAIL: "a-field",
    },
}
