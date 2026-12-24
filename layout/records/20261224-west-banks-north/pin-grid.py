#!/usr/bin/env python3
"""Which macro pins sit on OpenROAD's routing tracks, per macro origin.

usage: python3 pin-grid.py REQUEST.json MACRO.lef [--window UM]

Standard library only. Reads the macro origins from the request and the pin
figures from the macro abstract, and applies OpenROAD's own pin check
(drt io_parser_helper.cpp, checkFig, at 6cb3f2b704): a pin figure is on the
routing grid when a track of the pin's own layer passes through it, in either
track direction. This design's tracks come from the tech LEF through
make_tracks: met4 0.92 um pitch, 0.46 um offset; met3 0.68 um pitch, 0.34 um
offset.

The model is checked against this record's detailed-route log, where OpenROAD
prints `DRT-0418 Term ... has no pins on routing grid` for every off-grid
macro terminal: it reproduces that list for all 500 signal pins.

Prints, per macro: the off-grid count and names at the request's origin. Then,
within --window (default 1.5 um, 0.02 um steps), the origins nearest the
request's at which every signal pin is on-grid. That part is arithmetic, not a
route: it says where the pins land on tracks, nothing about congestion.
"""

import json
import re
import sys
from collections import Counter

PITCH = {"met4": (0.92, 0.46), "met3": (0.68, 0.34)}
STEP = 0.02


def load_pins(path):
    """{pin name: [(layer, x1, y1, x2, y2), ...]} for the signal pins."""
    with open(path, encoding="utf-8") as handle:
        lef = handle.read()
    pins = {}
    for name, body in re.findall(r"PIN\s+(\S+)\s*\n(.*?)END\s+\1", lef, re.S):
        if re.search(r"USE\s+(POWER|GROUND)", body):
            continue
        pins[name] = [
            (m.group(1), *(float(v) for v in m.groups()[1:]))
            for m in re.finditer(
                r"LAYER\s+(\S+)\s*;?\s*RECT\s+([-\d.]+)\s+([-\d.]+)\s+"
                r"([-\d.]+)\s+([-\d.]+)",
                body,
            )
        ]
    return pins


def off_grid(pins, x, y):
    """Names of the pins with no track of their layer through any figure."""
    off = []
    for name, figs in pins.items():
        found = False
        for layer, x1, y1, x2, y2 in figs:
            pitch, offset = PITCH[layer]
            for low, high in ((x1 + x, x2 + x), (y1 + y, y2 + y)):
                first = int((low - offset) / pitch) - 1
                if any(
                    low <= offset + pitch * k <= high
                    for k in (first, first + 1, first + 2)
                ):
                    found = True
                    break
            if found:
                break
        if not found:
            off.append(name)
    return off


def nearest_on_grid(pins, x, y, window):
    """(shift, dx, dy) of every STEP grid point within window that is clean."""
    n = int(round(window / STEP))
    clean = []
    for i in range(-n, n + 1):
        for j in range(-n, n + 1):
            dx, dy = round(i * STEP, 3), round(j * STEP, 3)
            if not off_grid(pins, x + dx, y + dy):
                clean.append((abs(dx) + abs(dy), dx, dy))
    clean.sort()
    return clean


def main():
    request_path, lef_path = sys.argv[1:3]
    window = 1.5
    if "--window" in sys.argv:
        window = float(sys.argv[sys.argv.index("--window") + 1])
    with open(request_path, encoding="utf-8") as handle:
        request = json.load(handle)
    pins = load_pins(lef_path)
    per_layer = Counter(figs[0][0] for figs in pins.values())
    print(
        f"{len(pins)} signal pins: "
        + ", ".join(f"{layer} {count}" for layer, count in sorted(per_layer.items()))
    )
    banks = []
    for macro in request["macros"]:
        assert macro["orientation"] == "R0", "edge model assumes R0"
        bank = int(re.search(r"g_bank\\\[(\d+)\\\]", macro["instance"]).group(1))
        banks.append((bank, float(macro["x_um"]), float(macro["y_um"])))
    total = 0
    for bank, x, y in sorted(banks):
        off = off_grid(pins, x, y)
        total += len(off)
        print(
            f"bank {bank} at ({x:g}, {y:g}): {len(off)} off-grid, "
            f"{len(pins) - len(off)} on-grid; off: {' '.join(sorted(off))}"
        )
    print(f"total off-grid: {total} of {len(pins) * len(banks)}")
    grid = (2 * int(round(window / STEP)) + 1) ** 2
    for bank, x, y in sorted(banks):
        clean = nearest_on_grid(pins, x, y, window)
        print(
            f"bank {bank}: {len(clean)} of {grid} origins within {window:g} um "
            f"(0.02 um steps) put every pin on-grid; nearest: "
            + "; ".join(f"({x + dx:.2f}, {y + dy:.2f})" for _, dx, dy in clean[:4])
        )
    west = sorted(b for b in banks if b[0] in (0, 1))
    if len(west) == 2:
        (_, x0, y0), (_, x1, y1) = west
        shared = [
            (dx, dy)
            for _, dx, dy in nearest_on_grid(pins, x0, y0, window)
            if not off_grid(pins, x1 + dx, y1 + dy)
        ]
        print(
            f"banks 0 and 1 moved by the same shift: {len(shared)} shared clean "
            "origins within the window"
        )


if __name__ == "__main__":
    main()
