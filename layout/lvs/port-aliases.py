#!/usr/bin/env python3
"""Check the top-level ports klt lvs could not anchor by name (#45).

    python3 -I layout/lvs/port-aliases.py REPORT.json[.gz] NETLIST.v[.gz]

The routed netlist aliases some input ports to an internal net
(``assign h_wdata[0] = wb_dat_i[0];``) and the layout names the net after the
internal side, so the port's own name anchors nothing. This checks that each
such port's reference net was matched, not heuristically, to the layout net of
exactly the alias name, and that these are all the unanchored ports.
"""

import gzip
import json
import re
import sys


def read(path):
    opener = gzip.open if path.endswith(".gz") else open
    with opener(path, "rt") as handle:
        return handle.read()


def main(report_path, netlist_path):
    report = json.loads(read(report_path))
    aliases = {
        port.upper(): net.upper()
        for net, port in re.findall(
            r"^ assign (\S+(?: \[\d+\])?) = (wb_\S+?);", read(netlist_path), re.M
        )
    }
    rows = {
        row["reference"].upper(): row
        for row in report["net_correspondence"]
        if row.get("reference")
    }
    bad = []
    for port, net in sorted(aliases.items()):
        row = rows.get(port)
        if not row or (row["layout"] or "").upper() != net or row["heuristic"]:
            bad.append((port, net, row and row["layout"]))
    unanchored = report["pin_set_difference"]["reference_only_pins_count"]
    print(f"aliased ports: {len(aliases)}; unanchored reference ports: {unanchored}")
    print(f"not matched to the alias net: {len(bad)}")
    for port, net, got in bad:
        print(f"  {port}: expected {net}, matched {got}")
    return 1 if bad or unanchored != len(aliases) or not aliases else 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))
