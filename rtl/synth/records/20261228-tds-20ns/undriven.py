#!/usr/bin/env python3
"""undriven.py NETLIST -- list net bits a flat gate-level netlist loads but drives.

    python3 undriven.py NETLIST

Reads a single-module (flat) netlist of library cells: every declared wire,
every instance pin and every continuous assignment. The drivers of a bit are
the top-level input ports, the output pins named in OUT, and, through an
`assign`, the drivers of the assigned expression. A bit that is only ever a
load is undriven: it simulates as x. Prints the counts and the undriven bits;
exits 1 when there is at least one, so it can gate a netlist.
"""
import re
import sys

OUT = {"Q", "Q_N", "X", "Y", "HI", "LO", "dout0", "dout1", "VPWR", "VGND"}
NAME = r"(\\.+?|[A-Za-z_]\w*)"


def main():
    src = open(sys.argv[1]).read()
    head = re.search(r"module\s+\w+\s*\((.*?)\);\s*(.*?)\n\s*wire", src, re.S)
    # name -> (hi, lo), or None for a scalar
    width, inputs = {}, set()
    for m in re.finditer(r"^\s*(input|output|inout)\s*(?:\[(\d+):(\d+)\])?\s*(.+?);\s*$", head.group(2), re.M):
        for n in m.group(4).split(","):
            width[n.strip()] = (int(m.group(2)), int(m.group(3))) if m.group(2) else None
            if m.group(1) == "input":
                inputs.add(n.strip())
    for m in re.finditer(r"^\s*wire\s*(?:\[(\d+):(\d+)\])?\s*" + NAME + r"\s*;", src, re.M):
        width[m.group(3).strip()] = (int(m.group(1)), int(m.group(2))) if m.group(1) else None

    def span(name, hi, lo):
        return [f"{name}[{i}]" for i in range(hi, lo - 1, -1)]

    def bits(expr):
        """The bits an expression names, MSB first (constants and odd text: nothing)."""
        expr = expr.strip()
        if expr.startswith("{") and expr.endswith("}"):
            out = []
            for part in expr[1:-1].split(","):
                out.extend(bits(part))
            return out
        m = re.match(r"^" + NAME + r"\s*(?:\[(\d+)(?::(\d+))?\])?$", expr)
        if not m:
            return []
        name = m.group(1).strip()
        if m.group(2) and m.group(3):
            return span(name, int(m.group(2)), int(m.group(3)))
        if m.group(2):
            return [f"{name}[{m.group(2)}]"]
        rng = width.get(name)
        return span(name, *rng) if rng else [name]

    driven, loads, aliases, instances = set(), set(), [], 0
    for p in inputs:
        driven.update(bits(p))
    for m in re.finditer(r"^\s*\w+\s+" + NAME + r"\s*\((.*?)\)\s*;", src, re.M | re.S):
        instances += 1
        for pm in re.finditer(r"\.(\w+)\s*\(((?:[^()]|\([^()]*\))*)\)", m.group(2)):
            (driven if pm.group(1) in OUT else loads).update(bits(pm.group(2)))
    for m in re.finditer(r"^\s*assign\s+(.+?)\s*=(?!=)\s*(.+?);\s*$", src, re.M):
        aliases.append((bits(m.group(1)), bits(m.group(2))))
    changed = True
    while changed:
        changed = False
        for lhs, rhs in aliases:
            for l, r in zip(lhs, rhs):
                if r in driven and l not in driven:
                    driven.add(l)
                    changed = True
    allbits = set()
    for name, rng in width.items():
        allbits.update(span(name, *rng) if rng else [name])
    undriven = sorted((b for b in loads & allbits if b not in driven), key=lambda b: (b.split("[")[0], int(b.split("[")[1][:-1]) if "[" in b else 0))
    print(f"netlist {sys.argv[1]}")
    print(f"instances {instances}; wire bits {len(allbits)}; load bits {len(loads & allbits)}; undriven load bits {len(undriven)}")
    for b in undriven:
        print(f"  {b}")
    return 1 if undriven else 0


if __name__ == "__main__":
    sys.exit(main())
