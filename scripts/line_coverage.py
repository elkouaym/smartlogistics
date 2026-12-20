"""Line coverage of the backend package, measured with sys.monitoring (Python 3.12+).

No plugin needed: the script runs the backend test suite in-process, records every line of
backend/smartlogistics that executes, and compares with the lines the compiler marks as
executable. Usage:

    python scripts/line_coverage.py            # whole suite
    python scripts/line_coverage.py -k runs    # extra arguments go to pytest
"""

from __future__ import annotations

import os
import sys
import types
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1] / "backend"
PACKAGE = BACKEND / "smartlogistics"
TOOL = sys.monitoring.COVERAGE_ID
executed: dict[str, set[int]] = {}


def _on_line(code: types.CodeType, line: int) -> object:
    if code.co_filename.startswith(str(PACKAGE)):
        executed.setdefault(code.co_filename, set()).add(line)
    return sys.monitoring.DISABLE  # each line is recorded once, then costs nothing


def _executable_lines(path: Path) -> set[int]:
    lines: set[int] = set()
    stack = [compile(path.read_text(encoding="utf-8"), str(path), "exec")]
    while stack:
        code = stack.pop()
        lines.update(line for _, _, line in code.co_lines() if line is not None)
        stack.extend(const for const in code.co_consts if isinstance(const, types.CodeType))
    return lines


def main() -> int:
    sys.monitoring.use_tool_id(TOOL, "line-coverage")
    sys.monitoring.register_callback(TOOL, sys.monitoring.events.LINE, _on_line)
    sys.monitoring.set_events(TOOL, sys.monitoring.events.LINE)
    os.chdir(BACKEND)
    sys.path.insert(0, str(BACKEND))
    import pytest  # imported after monitoring starts so module-level lines are counted

    status = pytest.main(["-q", "-p", "no:cacheprovider", *sys.argv[1:]])
    sys.monitoring.set_events(TOOL, 0)
    sys.monitoring.free_tool_id(TOOL)

    rows = []
    for path in sorted(PACKAGE.rglob("*.py")):
        lines = _executable_lines(path)
        hit = executed.get(str(path), set()) & lines
        rows.append((path.relative_to(BACKEND).as_posix(), len(lines), len(hit)))
    total = sum(r[1] for r in rows)
    covered = sum(r[2] for r in rows)
    width = max(len(r[0]) for r in rows)
    print(f"\n{'file':{width}}  lines  covered")
    for name, lines, hit in rows:
        print(f"{name:{width}}  {lines:5d}  {100 * hit / lines if lines else 100:6.1f} %")
    print(f"{'TOTAL':{width}}  {total:5d}  {100 * covered / total:6.1f} %")
    return int(status)


if __name__ == "__main__":
    raise SystemExit(main())
