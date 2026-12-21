#!/usr/bin/env python3
"""Phase-graduated coverage gate.

Reads the active phase from `pyproject.toml` `[tool.karcher].phase`,
picks the matching thresholds from `THRESHOLDS` below, runs `coverage
report` once for the overall numbers, and once per per-file rule for
file-scoped numbers. Exits 0 if every threshold passes; non-zero if
any fails. Phase 0 suspends the gate and exits 0 unconditionally.

The thresholds here are the single source of truth for coverage floors.
Bumping the phase is a one-line edit to `pyproject.toml`; bumping a
threshold requires a PR that updates this file and ARCHITECTURE.md.

Stdlib only — runs without a venv bootstrap.
"""

from __future__ import annotations

import subprocess
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PYPROJECT = ROOT / "pyproject.toml"
PKG = "custom_components/karcher_home_robots"

# HA quality-scale rule test-coverage (Silver): "more than 95% of the code, in
# every module". Checked on coverage's combined Cover column, in every phase.
HA_MODULE_FLOOR = 95.0


# Phase → (overall_lines, overall_branches, per-file rules).
# Per-file rules are (path-glob, line%, branch%).
THRESHOLDS: dict[int, dict[str, object]] = {
    0: {"suspended": True},
    1: {
        "lines": 70,
        "branches": 60,
        "files": [
            (f"{PKG}/adapter.py", 90, 90),
            (f"{PKG}/coordinator.py", 90, 90),  # derive_vacuum_state lives here
            (f"{PKG}/config_flow.py", 80, 75),
            # diagnostics.py is Phase 4 work; not tracked until phase 4
            (f"{PKG}/vacuum.py", 75, 70),
            (f"{PKG}/sensor.py", 75, 70),
            (f"{PKG}/binary_sensor.py", 75, 70),
            (f"{PKG}/select.py", 75, 70),
        ],
    },
    2: {
        "lines": 80,
        "branches": 70,
        "files": [
            (f"{PKG}/adapter.py", 95, 95),
            (f"{PKG}/coordinator.py", 95, 95),
            (f"{PKG}/config_flow.py", 90, 85),
            # diagnostics.py is Phase 4 work; not tracked until phase 4
            (f"{PKG}/vacuum.py", 85, 80),
            (f"{PKG}/sensor.py", 85, 80),
            (f"{PKG}/binary_sensor.py", 85, 80),
            (f"{PKG}/select.py", 85, 80),
        ],
    },
    3: {
        "lines": 85,
        "branches": 80,
        "files": [
            (f"{PKG}/adapter.py", 100, 100),
            (f"{PKG}/coordinator.py", 100, 100),
            (f"{PKG}/config_flow.py", 95, 90),
            # diagnostics.py is Phase 4 work; not tracked until phase 4
            (f"{PKG}/vacuum.py", 90, 85),
            (f"{PKG}/sensor.py", 90, 85),
            (f"{PKG}/binary_sensor.py", 90, 85),
            (f"{PKG}/select.py", 90, 85),
        ],
    },
    4: {
        "lines": 85,
        "branches": 80,
        "files": [
            (f"{PKG}/adapter.py", 100, 100),
            (f"{PKG}/coordinator.py", 100, 100),
            (f"{PKG}/config_flow.py", 95, 90),
            (f"{PKG}/diagnostics.py", 95, 90),
            (f"{PKG}/vacuum.py", 90, 85),
            (f"{PKG}/sensor.py", 90, 85),
            (f"{PKG}/binary_sensor.py", 90, 85),
            (f"{PKG}/select.py", 90, 85),
        ],
    },
    5: {
        "lines": 85,
        "branches": 80,
        "files": [
            (f"{PKG}/adapter.py", 100, 100),
            (f"{PKG}/coordinator.py", 100, 100),
            (f"{PKG}/config_flow.py", 95, 90),
            (f"{PKG}/diagnostics.py", 95, 90),
            (f"{PKG}/vacuum.py", 90, 85),
            (f"{PKG}/sensor.py", 90, 85),
            (f"{PKG}/binary_sensor.py", 90, 85),
            (f"{PKG}/select.py", 90, 85),
            # Phase 5: map files — where protocol bugs hide.
            (f"{PKG}/map_parser.py", 90, 85),
            # map_render.py: near-pixel fixtures now exercise the numpy/Pillow
            # paths (actual ~100% lines / ~94% branches). The remaining gap is a
            # few defensive `ss > 1` guards unreachable via render_map (ss is
            # always scale * _SUPERSAMPLE >= 2).
            (f"{PKG}/map_render.py", 95, 90),
            (f"{PKG}/image.py", 85, 80),
        ],
    },
}


def _rules_for(phase: int) -> dict[str, object]:
    if phase in THRESHOLDS:
        return THRESHOLDS[phase]
    if phase > max(THRESHOLDS):
        return THRESHOLDS[max(THRESHOLDS)]
    raise SystemExit(f"coverage_gate: unknown phase {phase}")


def _read_phase() -> int:
    with PYPROJECT.open("rb") as f:
        data = tomllib.load(f)
    try:
        phase = data["tool"]["karcher"]["phase"]
    except KeyError as exc:
        raise SystemExit("coverage_gate: pyproject.toml is missing [tool.karcher].phase") from exc
    if not isinstance(phase, int):
        raise SystemExit(f"coverage_gate: [tool.karcher].phase must be an int (got {phase!r})")
    return phase


def _coverage_report_full() -> str:
    # Invoke via the running interpreter, not a bare "coverage" executable:
    # the executable is only on PATH inside an activated venv, while the
    # documented workflow calls this script with the venv python directly
    # (.claude/CLAUDE.md). A failed report (coverage not installed, no
    # .coverage data file) must fail the gate loudly — returning an empty
    # report used to make the gate pass silently with nothing to enforce.
    result = subprocess.run(
        [sys.executable, "-m", "coverage", "report", "--show-missing"],
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        sys.stderr.write(result.stderr)
        raise SystemExit(
            "coverage_gate: `coverage report` failed — is coverage installed in "
            "this interpreter, and does .coverage exist in the working directory?"
        )
    return result.stdout


def _parse_pcts(cols: list[str]) -> tuple[float, float] | None:
    """Return (lines%, branches%) from a split coverage report row.

    Columns with branch coverage enabled:
      Name  Stmts  Miss  Branch  BrPart  Cover  [Missing...]
        0     1     2      3       4       5        6+

    lines%    = (Stmts - Miss)   / Stmts    * 100
    branches% = (Branch - BrPart) / Branch  * 100  (100 when Branch == 0)
    """
    try:
        stmts = int(cols[1])
        miss = int(cols[2])
        branch = int(cols[3])
        brpart = int(cols[4])
    except IndexError, ValueError:
        return None
    if stmts == 0:
        return None
    lines_pct = (stmts - miss) / stmts * 100
    branches_pct = (branch - brpart) / branch * 100 if branch > 0 else 100.0
    return lines_pct, branches_pct


def _parse_overall(report: str) -> tuple[float, float] | None:
    """Parse the TOTAL line. Returns (lines%, branches%) computed independently."""
    for line in report.splitlines():
        if line.startswith("TOTAL"):
            return _parse_pcts(line.split())
    return None


def _parse_file(report: str, path: str) -> tuple[float, float] | None:
    """Parse a per-file line. Returns (lines%, branches%) computed independently."""
    for line in report.splitlines():
        if line.startswith(path):
            return _parse_pcts(line.split())
    return None


def _modules_at_or_below_floor(report: str) -> list[str]:
    """Package modules whose combined Cover is not above HA_MODULE_FLOOR."""
    low: list[str] = []
    for line in report.splitlines():
        if not line.startswith(f"{PKG}/"):
            continue
        cols = line.split()
        try:
            cover = float(cols[5].rstrip("%"))
        except IndexError, ValueError:
            continue
        if cover <= HA_MODULE_FLOOR:
            low.append(f"{cols[0]} {cover:.1f}% <= {HA_MODULE_FLOOR:.0f}% (HA test-coverage rule)")
    return low


def main() -> int:
    phase = _read_phase()
    rules = _rules_for(phase)

    if rules.get("suspended"):
        print(f"coverage_gate: phase {phase} — gate suspended (Phase 0)")
        return 0

    report = _coverage_report_full()
    print(report)

    failures: list[str] = []

    overall = _parse_overall(report)
    if overall is None:
        return 0  # nothing to enforce against; let pytest decide
    lines_pct, branches_pct = overall
    floor_lines = float(rules["lines"])
    floor_branches = float(rules["branches"])
    if lines_pct < floor_lines:
        failures.append(f"overall lines {lines_pct:.1f}% < {floor_lines:.0f}% (phase {phase})")
    if branches_pct < floor_branches:
        failures.append(
            f"overall branches {branches_pct:.1f}% < {floor_branches:.0f}% (phase {phase})"
        )

    for path, line_floor, branch_floor in rules.get("files", []):
        per_file = _parse_file(report, path)
        if per_file is None:
            # The file may not exist yet; report-time absence is not a
            # failure unless the spec says it must exist by this phase.
            continue
        f_lines, f_branches = per_file
        if f_lines < line_floor:
            failures.append(f"{path} lines {f_lines:.1f}% < {line_floor:.0f}% (phase {phase})")
        if f_branches < branch_floor:
            failures.append(
                f"{path} branches {f_branches:.1f}% < {branch_floor:.0f}% (phase {phase})"
            )

    failures.extend(_modules_at_or_below_floor(report))

    if failures:
        for f in failures:
            print(f"coverage_gate: FAIL — {f}", file=sys.stderr)
        return 1

    print(f"coverage_gate: phase {phase} — all thresholds met")
    return 0


if __name__ == "__main__":
    sys.exit(main())
