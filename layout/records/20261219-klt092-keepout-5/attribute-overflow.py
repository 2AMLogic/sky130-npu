"""Attribute every overflow record of a global-route congestion report.

usage: uvx --from klayout-tools==0.9.2 python attribute-overflow.py REPORT.rpt BAND_UM

BAND_UM is the per-side margin around a macro footprint that counts as the
keep-out band (the request's `macros[].keepout` or `halo`; 0 when it sets
neither). Attribution is klt 0.9.2's `parse_congestion_report` over the four
MPL-0035 boxes below, which are the same in the baseline and keep-out runs.
OpenROAD prints every record's layer as `-`, so nothing here is per layer.
Each in-footprint record contributes once to its full set of source banks
and once to its distance bin, including records without bank nets.
"""

import collections
import re
import sys

from klayout_tools.place_and_route_reports import parse_congestion_report

BOXES = [
    ("u_banks/g_bank[0]", (11.0, 12.0, 710.89, 689.565)),
    ("u_banks/g_bank[1]", (11.0, 705.0, 710.89, 1382.565)),
    ("u_banks/g_bank[2]", (760.0, 712.0, 1459.89, 1389.565)),
    ("u_banks/g_bank[3]", (1560.0, 712.0, 2259.89, 1389.565)),
]
SIDES = ["left", "right", "top", "bottom"]
RECORD = re.compile(
    r"violation type:\s*(\w+) congestion\s*\n"
    r"(?:\s*srcs:([^\n]*)\n)?"
    r"\s*comment:\s*capacity:(-?\d+)\s+usage:(-?\d+)\s+congestion:(-?\d+)\s*\n"
    r"\s*bbox\s*=\s*\(([-\d.]+),\s*([-\d.]+)\)\s*-\s*\(([-\d.]+),\s*([-\d.]+)\)"
)
BANK = re.compile(r"g_bank\[(\d)\]")
BANK_IN_NET = re.compile(r"^net:u_banks/g_bank\\?\[(\d+)\\?\]")
DISTANCE = [
    (3.45, "<= 3.45 um (GCell on the edge)"),
    (10.35, "<= 10.35 um (one GCell in)"),
    (20.0, "<= 20 um"),
    (float("inf"), "> 20 um"),
]


def interface(net):
    net = re.sub(r"\\\[\d+\\\]", "[]", net.replace("net:", ""))
    return re.sub(r"\[\d+\]", "[]", net)


def print_inside_footprint(records):
    """Group units by source bank set, footprint, and distance from an edge."""
    cross = collections.Counter()
    distance = collections.Counter()
    footprints = dict(BOXES)
    for region, nets in records:
        if region["where"] != "inside_footprint":
            continue
        x1, y1, x2, y2 = footprints[region["macro"]]
        bx1, by1, bx2, by2 = region["bbox_um"]
        cx, cy = (bx1 + bx2) / 2, (by1 + by2) / 2
        gap = min(cy - y1, y2 - cy, cx - x1, x2 - cx)
        distance[next(name for limit, name in DISTANCE if gap <= limit)] += region[
            "overflow"
        ]

        source_banks = {
            match.group(1) for net in nets if (match := BANK_IN_NET.match(net))
        }
        footprint_bank = BANK.search(region["macro"]).group(1)
        cross[(tuple(sorted(source_banks)), footprint_bank)] += region["overflow"]

    print("inside a footprint, units by source bank set -> footprint bank:")
    for (source_banks, footprint_bank), units in sorted(cross.items()):
        sources = ", ".join(f"bank {bank}" for bank in source_banks) or "no bank net"
        print(f"  {sources} -> bank {footprint_bank}: {units}")
    print("inside a footprint, units by distance to the nearest edge of it:")
    for _, name in DISTANCE:
        print(f"  {name}: {distance[name]}")


def pair_records(report, regions):
    """Pair each attributed region with the nets its report record names."""
    pending = collections.defaultdict(list)
    for m in RECORD.finditer(report):
        key = (
            tuple(float(m.group(i)) for i in (6, 7, 8, 9)),
            m.group(1).lower(),
            int(m.group(3)),
            int(m.group(5)),
        )
        pending[key].append((m.group(2) or "").split())
    records = []
    for r in regions:
        key = (tuple(r["bbox_um"]), r["direction"], r["capacity"], r["overflow"])
        records.append((r, pending[key].pop(0)))
    assert not any(pending.values()), "unpaired report records"
    return records


def main():
    report, band = sys.argv[1], float(sys.argv[2])
    boxes = [
        {"instance": name, "footprint": box, "margin": dict.fromkeys(SIDES, band)}
        for name, box in BOXES
    ]
    with open(report, encoding="utf-8", errors="replace") as handle:
        text = handle.read()
    records = pair_records(text, parse_congestion_report(report, boxes, top_n=10**9))

    total = sum(r["overflow"] for r, _ in records)
    zero = [(r, n) for r, n in records if r["capacity"] == 0]
    bank = [(r, n) for r, n in records if any(BANK_IN_NET.match(net) for net in n)]

    def units_of(pairs):
        return sum(r["overflow"] for r, _ in pairs)

    print(f"records={len(records)} units={total}")
    print(f"capacity 0:       records={len(zero)} units={units_of(zero)}")
    both = [
        (r, n)
        for r, n in records
        if r["capacity"] == 0 and r["where"] == "inside_footprint"
    ]
    print(
        f"capacity 0, centre inside a footprint: records={len(both)} units={units_of(both)}"
    )
    print(f"names a bank net: records={len(bank)} units={units_of(bank)}")
    for r, n in records:
        if not any(BANK_IN_NET.match(net) for net in n):
            print(f"  no bank net: overflow={r['overflow']} nets={n}")

    where_n, where_u = collections.Counter(), collections.Counter()
    bank_n, bank_u = collections.Counter(), collections.Counter()
    for r, _ in records:
        w = r["where"] or "unattributed"
        where_n[w] += 1
        where_u[w] += r["overflow"]
        if r["macro"]:
            b = BANK.search(r["macro"]).group(1)
            bank_n[b] += 1
            bank_u[b] += r["overflow"]
    print(
        "where: " + "  ".join(f"{k}={where_n[k]}/{where_u[k]}" for k in sorted(where_n))
    )
    print(
        "by macro location (footprint or band): "
        + "  ".join(f"{k}={bank_n[k]}/{bank_u[k]}" for k in sorted(bank_n))
    )
    for d in ("horizontal", "vertical"):
        n = sum(1 for r, _ in records if r["direction"] == d)
        print(
            f"{d}: records={n} units={units_of([(r, x) for r, x in records if r['direction'] == d])}"
        )

    units = collections.Counter()
    for r, n in records:
        first = next((net for net in n if BANK_IN_NET.match(net)), n[0] if n else None)
        units[interface(first) if first else "(no sources)"] += r["overflow"]
    print("units by interface (first bank net, otherwise first source):")
    for k, v in units.most_common():
        print(f"  {v:6d}  {k}")
    print_inside_footprint(records)
    print("worst 12 (centre um, direction, overflow, capacity, bank, where):")
    for r, _ in records[:12]:
        x1, y1, x2, y2 = r["bbox_um"]
        b = BANK.search(r["macro"]).group(1) if r["macro"] else "-"
        centre = f"({(x1 + x2) / 2:.2f}, {(y1 + y2) / 2:.2f})"
        print(
            f"  {centre} {r['direction'][0]}"
            f" overflow={r['overflow']} capacity={r['capacity']} bank={b} {r['where']}"
        )


if __name__ == "__main__":
    main()
