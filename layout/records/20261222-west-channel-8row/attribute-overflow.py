"""Attribute a global-route congestion report to macro pin edges and regions.

usage: python3 attribute-overflow.py REPORT.rpt REQUEST.json MACRO.lef

Standard library only. Every figure is derived from the three files named on
the command line:

- REPORT.rpt   the raw OpenROAD GCell congestion report of one run
- REQUEST.json the klt place-and-route request of that run (macro origins)
- MACRO.lef    the macro abstract (footprint size, signal pin edges)

A record's overflow units are attributed twice: to the region that holds the
GCell centre, and to the pin edge of the first bank net the record names. The
net-to-pin map is the bank wrapper's (rtl/pdk/sky130/npu_sram_bank.v):
rw_addr -> addr0, r_addr -> addr1, rw_wdata -> din0, rw_we -> wmask0, and
dout0 / dout1 by name. All four macros are R0, so the LEF edge is the placed
edge. OpenROAD prints each record's layer as `-`, so nothing here is per layer.
"""

import collections
import json
import math
import re
import sys

GCELL_UM = 6.9  # GRT-0023 grid origin (0, 0); every report bbox is 6.9 um square
RECORD = re.compile(
    r"violation type:\s*(\w+) congestion\s*\n"
    r"(?:\s*srcs:([^\n]*)\n)?"
    r"\s*comment:\s*capacity:(-?\d+)\s+usage:(-?\d+)\s+congestion:(-?\d+)\s*\n"
    r"\s*bbox\s*=\s*\(([-\d.]+),\s*([-\d.]+)\)\s*-\s*\(([-\d.]+),\s*([-\d.]+)\)"
)
BANK_NET = re.compile(
    r"^net:u_banks/g_bank\\?\[(\d+)\\?\](?:\.u_bank/|\.)(\w+)\[(\d+)\]$"
)
NET_TO_PIN = {
    "rw_addr": "addr0",
    "r_addr": "addr1",
    "rw_wdata": "din0",
    "rw_we": "wmask0",
    "dout0": "dout0",
    "dout1": "dout1",
}


def lef_pin_edges(path):
    """Return ((width, height), {pin name: edge}) for the signal pins."""
    with open(path, encoding="utf-8") as handle:
        lef = handle.read()
    size = re.search(r"SIZE\s+([\d.]+)\s+BY\s+([\d.]+)", lef)
    width, height = float(size.group(1)), float(size.group(2))
    edges = {}
    pin = re.compile(
        r"^\s*PIN\s+(\S+)\s*$(.*?)^\s*END\s+\1\s*$", re.DOTALL | re.MULTILINE
    )
    for match in pin.finditer(lef):
        name, body = match.group(1), match.group(2)
        if re.search(r"USE\s+(POWER|GROUND)", body):
            continue
        touched = set()
        for rect in re.finditer(
            r"RECT\s+([-\d.]+)\s+([-\d.]+)\s+([-\d.]+)\s+([-\d.]+)", body
        ):
            x1, y1, x2, y2 = (float(v) for v in rect.groups())
            if min(x1, x2) <= 1e-6:
                touched.add("west")
            if max(x1, x2) >= width - 1e-6:
                touched.add("east")
            if min(y1, y2) <= 1e-6:
                touched.add("south")
            if max(y1, y2) >= height - 1e-6:
                touched.add("north")
        assert len(touched) == 1, (name, touched)
        edges[name] = touched.pop()
    return (width, height), edges


def main():
    report_path, request_path, lef_path = sys.argv[1:4]
    (width, height), pin_edge = lef_pin_edges(lef_path)
    with open(request_path, encoding="utf-8") as handle:
        request = json.load(handle)
    boxes = {}
    for macro in request["macros"]:
        bank = int(re.search(r"g_bank\\\[(\d+)\\\]", macro["instance"]).group(1))
        assert macro["orientation"] == "R0"
        x, y = float(macro["x_um"]), float(macro["y_um"])
        boxes[bank] = (x, y, x + width, y + height)

    per_edge = collections.Counter(pin_edge.values())
    print(
        f"macro footprint {width} x {height} um; signal pins per edge: "
        + ", ".join(f"{e} {per_edge[e]}" for e in ("north", "south", "west", "east"))
    )

    b0, b1 = boxes[0], boxes[1]
    gap = b1[1] - b0[3]
    first_clear = math.ceil(b0[3] / GCELL_UM - 1e-9)
    last_clear = math.floor(b1[1] / GCELL_UM + 1e-9) - 1
    print(
        f"west channel: bank 0 north edge y={b0[3]:.3f}, bank 1 south edge "
        f"y={b1[1]:.3f}, gap {gap:.3f} um = {gap / GCELL_UM:.2f} GCell heights; "
        f"GCell rows {first_clear}..{last_clear} "
        f"(y {first_clear * GCELL_UM:.1f}..{(last_clear + 1) * GCELL_UM:.1f}) "
        f"lie wholly between the footprints: {last_clear - first_clear + 1} rows"
    )
    print(
        f"west channel pins: bank 0 north {per_edge['north']} + bank 1 south "
        f"{per_edge['south']} = {per_edge['north'] + per_edge['south']}"
    )
    print(
        f"bank 0 south edge to die edge: {b0[1]:.3f} um = {b0[1] / GCELL_UM:.2f} "
        f"GCell heights, {per_edge['south']} pins; bank 0 west edge to die edge: "
        f"{b0[0]:.3f} um = {b0[0] / GCELL_UM:.2f} GCell widths, {per_edge['west']} pins"
    )

    def region(cx, cy):
        for bank, (x1, y1, x2, y2) in sorted(boxes.items()):
            if x1 <= cx <= x2 and y1 <= cy <= y2:
                return f"inside bank {bank} footprint"
        if cx <= b0[2] and b0[3] < cy < b1[1]:
            return "west channel (between banks 0 and 1)"
        if cy < b0[1] and cx <= b0[2]:
            return "strip south of bank 0"
        if cx < b0[0]:
            return "strip west of banks 0 and 1"
        return "elsewhere"

    def net_class(nets):
        for net in nets:
            match = BANK_NET.match(net)
            if match and match.group(2) in NET_TO_PIN:
                pin = f"{NET_TO_PIN[match.group(2)]}[{match.group(3)}]"
                return f"bank {match.group(1)} {pin_edge[pin]} edge", NET_TO_PIN[
                    match.group(2)
                ]
        if any("clk" in net for net in nets):
            return "clock net", "clk"
        return "other net", "other"

    with open(report_path, encoding="utf-8", errors="replace") as handle:
        text = handle.read()
    records = units = zero_units = 0
    by_region = collections.Counter()
    by_class = collections.Counter()
    by_class_pin = collections.defaultdict(collections.Counter)
    cross = collections.Counter()
    nets_by_class = collections.defaultdict(set)
    for match in RECORD.finditer(text):
        nets = (match.group(2) or "").split()
        capacity, overflow = int(match.group(3)), int(match.group(5))
        x1, y1, x2, y2 = (float(match.group(i)) for i in (6, 7, 8, 9))
        where = region((x1 + x2) / 2, (y1 + y2) / 2)
        klass, pin = net_class(nets)
        records += 1
        units += overflow
        zero_units += overflow if capacity == 0 else 0
        by_region[where] += overflow
        by_class[klass] += overflow
        by_class_pin[klass][pin] += overflow
        cross[(klass, where)] += overflow
        for net in nets:
            bank_net = BANK_NET.match(net)
            if bank_net and bank_net.group(2) in NET_TO_PIN:
                pin_name = f"{NET_TO_PIN[bank_net.group(2)]}[{bank_net.group(3)}]"
                nets_by_class[
                    f"bank {bank_net.group(1)} {pin_edge[pin_name]} edge"
                ].add(net)

    print(f"records={records} units={units} units_at_capacity_0={zero_units}")
    print("units by region of the GCell centre:")
    for where, value in by_region.most_common():
        print(f"  {value:6d}  {where}")
    print(
        "units by pin edge of the first bank net named (nets= distinct nets on that edge named anywhere):"
    )
    for klass, value in by_class.most_common():
        pins = ", ".join(f"{p} {v}" for p, v in by_class_pin[klass].most_common())
        named = f"  nets={len(nets_by_class[klass])}" if klass in nets_by_class else ""
        print(f"  {value:6d}  {klass}  [{pins}]{named}")
    print("units by pin edge -> region:")
    for (klass, where), value in sorted(cross.items(), key=lambda kv: (-kv[1], kv[0])):
        print(f"  {value:6d}  {klass} -> {where}")


if __name__ == "__main__":
    main()
