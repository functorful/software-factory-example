"""Says what the tree check finds about the code that is running."""

import sys
from pathlib import Path

sys.path.append(sys.argv[1] if len(sys.argv) > 1 else str(Path(__file__).parents[2]))

from control_plane.evidence.worktree import inspect_running_code  # noqa: E402

state = inspect_running_code()
print("clean" if state.clean else "dirty", state.commit)
for finding in state.findings:
    print(finding.reason, finding.path)
