#!/usr/bin/env python3
"""Tabulate OpenROAD's detailed-route iterations and final DRC from a route log.

    python3 route-iterations.py <openroad route stdout.log[.gz]> [...]

For each log, prints the global-route congestion report, the pin-access
counts, and each detailed-route call's numbered iterations. An iteration
includes progress points (percent, violations, elapsed) and the final
`DRT-0199` violation count with its summary. A log cut off mid-iteration
ends at its last progress point.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import gzip
import re
import sys

PROGRESS = re.compile(r"Completing (\d+)% with (\d+) violations\.")
ELAPSED = re.compile(r"^\s*elapsed time = (\S+), memory")
ITER = re.compile(r"\[INFO DRT-0195\]\s+Start (\d+)(?:th|st|nd|rd)(?: .+)? iteration\.")
VIOL_COUNT = re.compile(r"\[INFO DRT-0199\]\s+Number of violations = (\d+)\.")
PIN_COUNT = re.compile(r"#(stdCellGenAp|stdCellValidPlanarAp|stdCellValidViaAp|stdCellPinNoAp|"
                       r"macroGenAp|macroValidPlanarAp|macroValidViaAp|macroNoAp)\s+=\s+(\d+)")
GRT_ROW = re.compile(r"^(li1|met\d|Total)\s+(\d+)\s+(\d+)\s+([\d.]+)%")
OFF_GRID = re.compile(r"DRT-0418")


@dataclass
class Iteration:
    number: int
    progress: list[tuple[str, str, str]] = field(default_factory=list)
    summary: list[str] = field(default_factory=list)


def open_log(path: str):
    if path.endswith(".gz"):
        return gzip.open(path, "rt", errors="replace")
    return open(path, encoding="utf-8", errors="replace")


def main(argv: list[str]) -> int:
    if len(argv) < 2:
        print(__doc__, file=sys.stderr)
        return 2
    for path in argv[1:]:
        calls: list[list[Iteration]] = []
        call: list[Iteration] | None = None
        iteration: Iteration | None = None
        grt: list[str] = []
        pins: dict[str, str] = {}
        off_grid = 0
        header = ""
        with open_log(path) as handle:
            lines = handle.read().splitlines()
        for line in lines:
            if line.startswith("OpenROAD "):
                header = line.strip()
            m = GRT_ROW.match(line)
            if m:
                grt.append(f"{m.group(1):6s} resource {m.group(2):>9s} demand {m.group(3):>8s} usage {m.group(4)}%")
            m = PIN_COUNT.search(line)
            if m:
                pins[m.group(1)] = m.group(2)
            if OFF_GRID.search(line):
                off_grid += 1
            if line.startswith("[INFO DRT-0194]"):
                call = []
                calls.append(call)
                iteration = None
                continue
            if line.startswith("[INFO DRT-0198]"):
                call = None
                iteration = None
                continue
            if call is None:
                continue
            m = ITER.match(line)
            if m:
                iteration = Iteration(int(m.group(1)))
                call.append(iteration)
                continue
            if iteration is None:
                continue
            m = PROGRESS.search(line)
            if m:
                iteration.progress.append((m.group(1), m.group(2), ""))
                continue
            m = ELAPSED.search(line)
            if m and iteration.progress:
                pct, viol, _ = iteration.progress[-1]
                iteration.progress[-1] = (pct, viol, m.group(1))
                continue
            m = VIOL_COUNT.search(line)
            if m:
                iteration.summary = [f"violations {m.group(1)}"]
                continue
            if iteration.summary and line.strip() and not line.startswith(("[INFO", "    ")):
                iteration.summary.append(line.rstrip())
        print(f"== {path}")
        print(header)
        if grt:
            print("global routing, final congestion report:")
            for row in grt:
                print("  " + row)
        if pins:
            print("pin access: " + ", ".join(f"{k}={pins[k]}" for k in pins))
        print(f"DRT-0418 (macro terminal off the routing grid): {off_grid} lines")
        for index, call in enumerate(calls, 1):
            print(f"detailed_route call {index}:")
            for iteration in call:
                print(f"iteration {iteration.number}:")
                for pct, viol, elapsed in iteration.progress:
                    print(f"  {pct:>3s}%  {viol:>7s} violations  {elapsed}")
                for line in iteration.summary:
                    print("  " + line)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
