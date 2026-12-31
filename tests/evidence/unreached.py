"""Runs all tests and prints the lines of the control plane that they did not reach.

python3 -I -S -B tests/evidence/unreached.py

Counts only this program. Lines that run in a program started by a test show up here as
not reached, although they ran.
"""

import sys
import types
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.append(str(ROOT))
CODE = ROOT / "control_plane"
TOOL = sys.monitoring.COVERAGE_ID


def main() -> int:
    reached: set[tuple[str, int]] = set()
    code_folder = str(CODE)

    def on_line(code: types.CodeType, line: int):
        if code.co_filename.startswith(code_folder):
            reached.add((code.co_filename, line))
        return sys.monitoring.DISABLE

    sys.monitoring.use_tool_id(TOOL, "unreached")
    sys.monitoring.register_callback(TOOL, sys.monitoring.events.LINE, on_line)
    sys.monitoring.set_events(TOOL, sys.monitoring.events.LINE)
    suite = unittest.defaultTestLoader.discover(
        str(ROOT / "tests"), top_level_dir=str(ROOT)
    )
    result = unittest.TextTestRunner(verbosity=0).run(suite)
    sys.monitoring.set_events(TOOL, 0)

    total = missed = 0
    for path in sorted(CODE.rglob("*.py")):
        lines = _lines(compile(path.read_text(), str(path), "exec"))
        text = path.read_text().splitlines()
        total += len(lines)
        for line in sorted(lines - {n for f, n in reached if f == str(path)}):
            missed += 1
            print(f"{path.relative_to(ROOT)}:{line}: {text[line - 1].strip()}")
    print(f"{missed} of {total} lines not reached")
    return 0 if result.wasSuccessful() else 1


def _lines(code: types.CodeType) -> set[int]:
    lines = {line for _, _, line in code.co_lines() if line}
    for part in code.co_consts:
        # Python runs type annotations only when someone asks for them.
        if isinstance(part, types.CodeType) and part.co_name != "__annotate__":
            lines |= _lines(part)
    return lines


if __name__ == "__main__":
    sys.exit(main())
