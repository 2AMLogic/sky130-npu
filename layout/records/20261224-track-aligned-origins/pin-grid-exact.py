#!/usr/bin/env python3
"""OpenROAD's macro pin-on-track check (DRT-0418), in integer DBU.

usage: python3 pin-grid-exact.py REQUEST.json MACRO.lef TECH.tlef
                        [--log ROUTE_LOG] [--window UM]

Standard library only, integer arithmetic throughout (sky130 LEF: 1000 DBU
per um, so 1 DBU = 1 nm). It follows OpenROAD `6cb3f2b704`:

  - `getTrackLocs` (drt/src/io/io_parser_helper.cpp): a track counts when
    start + k * spacing lies in [low, high], both ends inclusive. A track on
    a pin edge is a track through the pin.
  - `checkFig`, rect branch (same file): horzTracks are the tracks in
    [yMin, yMax], vertTracks those in [xMin, xMax]. With USENONPREFTRACKS
    (drt/src/drt-global.h, default true) on a layer that is not in the
    router's unidirectional list, a rectangle is on-grid when either set is
    non-empty; otherwise only the set for the layer's LEF direction counts.
  - Track grids are what `make_tracks` derives from each layer's PITCH and
    OFFSET in the tech LEF, in both directions.

The previous record's `pin-grid.py` is a float model of the same check. Where
a track lies exactly on a pin edge it cannot decide the pin: the float sum
`786.6 + 0.08` is not the float `786.68`. At the origins of the record this
script belongs to many pins are in that state.

`--log ROUTE_LOG` compares the off-grid sets with the `DRT-0418` lines of the
route log of the request being checked, per bank, and says whether each pin
that is on-grid only through an edge appears there. `--window UM` scans the
origins around each macro's, in manufacturing-grid steps, for the nearest one
at which every pin has a crossing track strictly inside it. That part is
arithmetic, not a route.
"""

import gzip
import json
import re
import sys

RULES = {True: "either track direction (USENONPREFTRACKS)", False: "layer direction only"}


def um_to_dbu(value, per_um):
    """A LEF decimal in um as an exact integer DBU (no binary float)."""
    places = len(str(per_um)) - 1
    whole, _, frac = value.lstrip("-").partition(".")
    assert len(frac) <= places, f"{value} um is finer than one DBU"
    units = int(whole or "0") * per_um + int((frac or "0").ljust(places, "0"))
    return -units if value.startswith("-") else units


def origin_dbu(um):
    """A request coordinate in um as OpenROAD stores it, rounded to the DBU."""
    assert um == round(um, 3), f"{um} um is finer than one DBU"
    return int(round(um * 1000))


def read_text(path):
    with open(path, "rb") as handle:
        magic = handle.read(2)
    opener = gzip.open if magic == b"\x1f\x8b" else open
    with opener(path, "rt", encoding="utf-8", errors="replace") as handle:
        return handle.read()


def load_pins(path):
    """{pin name: [(layer, x1, y1, x2, y2), ...]} in DBU, signal pins only."""
    text = read_text(path)
    per_um = int(re.search(r"DATABASE MICRONS\s+(\d+)", text).group(1))
    pins = {}
    for name, body in re.findall(r"PIN\s+(\S+)\s*\n(.*?)END\s+\1", text, re.S):
        if re.search(r"USE\s+(POWER|GROUND)", body):
            continue
        pins[name] = [
            (m.group(1), *(um_to_dbu(v, per_um) for v in m.groups()[1:]))
            for m in re.finditer(
                r"LAYER\s+(\S+)\s*;?\s*RECT\s+([-\d.]+)\s+([-\d.]+)\s+"
                r"([-\d.]+)\s+([-\d.]+)",
                body,
            )
        ]
    return pins


def load_tech(path, layers):
    """({layer: (pitch, offset, horizontal)}, manufacturing grid), in DBU."""
    text = read_text(path)
    per_um = int(re.search(r"DATABASE MICRONS\s+(\d+)", text).group(1))
    grid = um_to_dbu(re.search(r"MANUFACTURINGGRID\s+([\d.]+)", text).group(1), per_um)
    table = {}
    for layer in layers:
        block = re.search(r"LAYER\s+%s\s*\n(.*?)END\s+%s" % (layer, layer), text, re.S).group(1)
        pitch, offset = (
            um_to_dbu(re.search(r"^\s*%s\s+([\d.]+)" % key, block, re.M).group(1), per_um)
            for key in ("PITCH", "OFFSET")
        )
        horizontal = re.search(r"^\s*DIRECTION\s+(\S+)", block, re.M).group(1) == "HORIZONTAL"
        table[layer] = (pitch, offset, horizontal)
    return table, grid


def track_locs(low, high, pitch, offset):
    """getTrackLocs for one track pattern: the tracks in [low, high]."""
    quot = abs(low - offset) // pitch
    k = quot if low >= offset else -quot
    k = max(k, 0)
    if k * pitch + offset < low:
        k += 1
    found = []
    while k * pitch + offset <= high:
        found.append(k * pitch + offset)
        k += 1
    return found


def crossings(fig, x, y, tracks, grid, wrong_way):
    """[(track, low, high)] for one pin rectangle at origin (x, y), under one
    of the two rules: empty when the rectangle is off-grid."""
    layer, x1, y1, x2, y2 = fig
    box = [x1 + x, y1 + y, x2 + x, y2 + y]
    assert all(v % grid == 0 for v in box), f"off the manufacturing grid: {box}"
    pitch, offset, horizontal = tracks[layer]
    horz = [(t, box[1], box[3]) for t in track_locs(box[1], box[3], pitch, offset)]
    vert = [(t, box[0], box[2]) for t in track_locs(box[0], box[2], pitch, offset)]
    if wrong_way:
        return horz + vert
    return horz if horizontal else vert


def check_pin(figs, x, y, tracks, grid, wrong_way):
    """(on_grid, strict, margin) for a pin. margin: the largest, over every
    crossing track of every rectangle, of the distance to the nearer edge, in
    DBU; 0 when every crossing track is on an edge. strict: margin > 0, some
    crossing track lies strictly inside a rectangle."""
    crossing = [c for f in figs for c in crossings(f, x, y, tracks, grid, wrong_way)]
    if not crossing:
        return False, False, None
    margin = max(min(t - lo, hi - t) for t, lo, hi in crossing)
    return True, margin > 0, margin


def bank_of(macro):
    return int(re.search(r"g_bank\\\[(\d+)\\\]", macro["instance"]).group(1))


def evaluate(request, pins, tracks, grid, wrong_way):
    """{bank: (x, y, {pin name: (on_grid, strict, margin)})}."""
    out = {}
    for macro in request["macros"]:
        assert macro["orientation"] == "R0", "the R0 transform is the identity"
        x, y = origin_dbu(macro["x_um"]), origin_dbu(macro["y_um"])
        out[bank_of(macro)] = (
            x,
            y,
            {name: check_pin(figs, x, y, tracks, grid, wrong_way) for name, figs in pins.items()},
        )
    return out


def off_grid(res):
    return sorted(n for n, (ok, _, _) in res.items() if not ok)


def edge_only(res):
    """Sorted names of the pins that are on-grid with no crossing track
    strictly inside them: on-grid through a track on a pin edge, and nowhere
    else."""
    return sorted(n for n, (ok, strict, _) in res.items() if ok and not strict)


def nearest_strict(pins, x, y, tracks, grid, window):
    """Within +-window of (x, y), in manufacturing-grid steps, the shift to
    the nearest origin at which every pin has a crossing track strictly
    inside, and the worst margin there. None when there is no such origin."""
    best = None
    steps = window // grid
    for dx in range(-steps, steps + 1):
        for dy in range(-steps, steps + 1):
            worst = None
            for figs in pins.values():
                _, strict, margin = check_pin(figs, x + dx * grid, y + dy * grid, tracks, grid, True)
                if not strict:
                    break
                worst = margin if worst is None else min(worst, margin)
            else:
                key = (abs(dx) + abs(dy), dx, dy)
                if best is None or key < best[0]:
                    best = (key, worst)
    if best is None:
        return None
    (_, dx, dy), worst = best
    return dx * grid, dy * grid, worst


def log_off_grid(path):
    """{bank: set(pin names OpenROAD reported with DRT-0418)}."""
    found = {}
    for bank, pin in re.findall(
        r"DRT-0418\] Term u_banks/g_bank\\\[(\d+)\\\]\S*/(\S+) has no pins on routing grid",
        read_text(path),
    ):
        found.setdefault(int(bank), set()).add(pin)
    return found


def main():
    request_path, lef_path, tech_path = sys.argv[1:4]
    log_path = sys.argv[sys.argv.index("--log") + 1] if "--log" in sys.argv else None
    window = (
        int(round(float(sys.argv[sys.argv.index("--window") + 1]) * 1000))
        if "--window" in sys.argv
        else 0
    )
    with open(request_path, encoding="utf-8") as handle:
        request = json.load(handle)
    pins = load_pins(lef_path)
    tracks, grid = load_tech(tech_path, sorted({f[0] for figs in pins.values() for f in figs}))
    print(
        f"{len(pins)} signal pins; "
        + ", ".join(
            f"{layer} pitch {p / 1000:g} um offset {o / 1000:g} um"
            f" {'horizontal' if h else 'vertical'}"
            for layer, (p, o, h) in sorted(tracks.items())
        )
        + f"; manufacturing grid {grid} nm; integer DBU"
    )

    both = {wrong_way: evaluate(request, pins, tracks, grid, wrong_way) for wrong_way in (True, False)}
    logged = log_off_grid(log_path) if log_path else None
    for wrong_way in (True, False):
        per_bank = both[wrong_way]
        total = sum(len(off_grid(res)) for _, _, res in per_bank.values())
        line = " | ".join(
            f"bank {bank}: {len(off_grid(res))} off-grid" for bank, (_, _, res) in sorted(per_bank.items())
        )
        print(f"{RULES[wrong_way]}: {line} | total {total} of {len(pins) * len(per_bank)}")
        if logged is not None:
            same = all(
                off_grid(res) == sorted(logged.get(bank, set()))
                for bank, (_, _, res) in per_bank.items()
            )
            print(
                f"versus the route log ({sum(len(v) for v in logged.values())} DRT-0418 lines): "
                f"{'identical per bank' if same else 'DIFFERENT'}"
            )

    for bank, (x, y, res) in sorted(both[True].items()):
        off = off_grid(res)
        edge = edge_only(res)
        print(f"bank {bank} at ({x / 1000:g}, {y / 1000:g}): {len(off)} off-grid; off: {' '.join(off)}")
        if logged is not None:
            print(
                f"  on-grid only through a track on a pin edge: {len(edge)}; "
                f"of these in the route log's list: {sum(n in logged.get(bank, set()) for n in edge)}"
            )
        else:
            print(f"  on-grid only through a track on a pin edge: {len(edge)}")
        if window:
            near = nearest_strict(pins, x, y, tracks, grid, window)
            if near:
                dx, dy, worst = near
                print(
                    f"  nearest origin with every pin's track strictly inside, within "
                    f"{window / 1000:g} um: ({(x + dx) / 1000:.3f}, {(y + dy) / 1000:.3f}), "
                    f"shift ({dx / 1000:+.3f}, {dy / 1000:+.3f}) um, worst margin {worst} nm"
                )
            else:
                print(f"  no origin within {window / 1000:g} um has every pin's track strictly inside")


if __name__ == "__main__":
    main()
