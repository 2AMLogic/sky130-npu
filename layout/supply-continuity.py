#!/usr/bin/env python3
"""Check macro supply continuity in a routed stream, from the drawn metal.

Usage: supply-continuity.py STREAM.gds[.gz] MACRO.lef

Builds connectivity over met3, via3, met4, via4 and met5 only, then probes the
centre of every supply ring rectangle of the macro's LEF at every instance in
the stream. It passes when each supply is one net across all instances, the two
supplies are different nets, and each net has metal outside every macro
footprint. Lower layers are left out, so a pass cannot come from them, and a
short through them is not seen. This is a continuity check, not LVS.
"""
import re
import sys

import klayout.db as db

LAYERS = {"met3": (70, 20), "via3": (70, 44), "met4": (71, 20),
          "via4": (71, 44), "met5": (72, 20)}


def lef_supply_rects(path):
    pins, pin, layer = {}, None, None
    for line in open(path):
        words = line.split()
        if words[:1] == ["PIN"] and words[1] in ("vccd1", "vssd1"):
            pin = words[1]
        elif pin and words[:2] == ["END", pin]:
            pin = None
        elif pin and words[:1] == ["LAYER"]:
            layer = words[1]
        elif pin and words[:1] == ["RECT"]:
            pins.setdefault(pin, []).append((layer, db.DBox(*map(float, words[1:5]))))
    return pins


def main(stream, lef):
    macro = re.search(r"^MACRO\s+(\S+)", open(lef).read(), re.M).group(1)
    pins = lef_supply_rects(lef)
    layout = db.Layout()
    layout.read(stream)
    top = layout.top_cell()
    instances = [i for i in top.each_inst() if i.cell.name == macro]

    l2n = db.LayoutToNetlist(db.RecursiveShapeIterator(layout, top, []))
    regions = {}
    for name, (number, datatype) in LAYERS.items():
        regions[name] = l2n.make_polygon_layer(layout.layer(number, datatype), name)
        l2n.connect(regions[name])
    for lower, via, upper in (("met3", "via3", "met4"), ("met4", "via4", "met5")):
        l2n.connect(regions[lower], regions[via])
        l2n.connect(regions[via], regions[upper])
    l2n.extract_netlist()

    footprints = db.Region()
    for inst in instances:
        footprints.insert(inst.bbox())

    ok = len(instances) > 0 and set(pins) == {"vccd1", "vssd1"}
    print(f"{len(instances)} instances of {macro}")
    found = {}
    for pin, rects in sorted(pins.items()):
        nets = {}
        missed = 0
        for inst in instances:
            for layer, box in rects:
                point = inst.dcplx_trans * box.center()
                net = l2n.probe_net(regions[layer], point)
                if net is None:
                    missed += 1
                else:
                    nets[(net.circuit().name, net.cluster_id)] = net
        outside = 0
        if len(nets) == 1:
            net = next(iter(nets.values()))
            for name in ("met4", "met5"):
                outside += (l2n.shapes_of_net(net, regions[name], True) - footprints).count()
        print(f"{pin}: {len(instances) * len(rects)} probes, {missed} without metal, "
              f"{len(nets)} net(s), {outside} met4/met5 polygons outside the macros")
        ok = ok and missed == 0 and len(nets) == 1 and outside > 0
        found[pin] = set(nets)
    shorted = bool(found.get("vccd1", set()) & found.get("vssd1", set()))
    print(f"vccd1 and vssd1 share a net: {'yes' if shorted else 'no'}")
    ok = ok and not shorted
    print("PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))
