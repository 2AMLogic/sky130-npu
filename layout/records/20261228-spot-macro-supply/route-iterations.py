#!/usr/bin/env python3
"""Tabulate OpenROAD's detailed-route iterations and final DRC from a route log.

    python3 route-iterations.py <openroad route stdout.log[.gz]> [...]

For each log, prints every optimization iteration's progress points (percent,
violations, elapsed), the `DRT-0199` violation table that ends each iteration,
the global-route congestion report, and the pin-access counts. The numbers are
read off the log, nothing is recomputed. A log cut off mid-iteration ends at
its last progress line, which is what a run stopped by hand or by a job
timeout leaves.
"""

from __future__ import annotations

import gzip
import re
import sys

PROGRESS = re.compile(r"Completing (\d+)% with (\d+) violations\.")
ELAPSED = re.compile(r"elapsed time = (\S+), memory")
ITER = re.compile(r"Start (\d+)(?:th|st|nd|rd) optimization iteration\.")
VIOL_COUNT = re.compile(r"\[INFO DRT-0199\]\s+Number of violations = (\d+)\.")
PIN_COUNT = re.compile(r"#(stdCellGenAp|stdCellValidPlanarAp|stdCellValidViaAp|stdCellPinNoAp|"
                       r"macroGenAp|macroValidPlanarAp|macroValidViaAp|macroNoAp)\s+=\s+(\d+)")
GRT_ROW = re.compile(r"^(li1|met\d|Total)\s+(\d+)\s+(\d+)\s+([\d.]+)%")
OFF_GRID = re.compile(r"DRT-0418")


def open_log(path: str):
    if path.endswith(".gz"):
        return gzip.open(path, "rt", errors="replace")
    return open(path, encoding="utf-8", errors="replace")


def main(argv: list[str]) -> int:
    if len(argv) < 2:
        print(__doc__, file=sys.stderr)
        return 2
    for path in argv[1:]:
        iter_no = None
        rows: list[tuple[str, list[tuple[str, str, str]]]] = []
        tables: dict[str, list[str]] = {}
        grt: list[str] = []
        pins: dict[str, str] = {}
        off_grid = 0
        header = ""
        passes = []  # one (rows, tables) per detailed_route call
        with open_log(path) as handle:
            lines = handle.read().splitlines()
        for line in lines:
            if line.startswith("OpenROAD "):
                header = line.strip()
            # A route stage with antenna repair calls detailed_route twice;
            # keep each call's iteration numbers apart.
            if "DRT-0194" in line:
                rows, tables, iter_no = [], {}, None
                passes.append((rows, tables))
                continue
            m = ITER.search(line)
            if m:
                iter_no = str(int(m.group(1)))
                rows.append((iter_no, []))
                continue
            m = PROGRESS.search(line)
            if m and rows:
                rows[-1][1].append([m.group(1), m.group(2), ""])
                continue
            m = ELAPSED.search(line)
            if m and rows and rows[-1][1]:
                rows[-1][1][-1][2] = m.group(1)
                continue
            m = VIOL_COUNT.search(line)
            if m and rows:
                iter_no = str(int(rows[-1][0]))
                tables[iter_no] = [f"violations {m.group(1)}"]
                continue
            if iter_no in tables and line.strip() and not line.startswith(("[INFO", "    ")):
                tables[iter_no].append(line.rstrip())
            m = GRT_ROW.match(line)
            if m:
                grt.append(f"{m.group(1):6s} resource {m.group(2):>9s} demand {m.group(3):>8s} usage {m.group(4)}%")
            m = PIN_COUNT.search(line)
            if m:
                pins[m.group(1)] = m.group(2)
            if OFF_GRID.search(line):
                off_grid += 1
        print(f"== {path}")
        print(header)
        if grt:
            print("global routing, final congestion report:")
            for row in grt:
                print("  " + row)
        if pins:
            print("pin access: " + ", ".join(f"{k}={pins[k]}" for k in pins))
        print(f"DRT-0418 (macro terminal off the routing grid): {off_grid} lines")
        for index, (rows, tables) in enumerate(passes, 1):
            print(f"detailed_route call {index}:")
            for number, points in rows:
                print(f"iteration {number}:")
                for pct, viol, elapsed in points:
                    print(f"  {pct:>3s}%  {viol:>7s} violations  {elapsed}")
                for line in tables.get(number, []):
                    print("  " + line)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
