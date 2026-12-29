#!/usr/bin/env python3
"""compare.py -- repair, adders and both together, by #264's table definitions.

    python3 compare.py > compare.md
    python3 compare.py STA_RECORD NETLIST | diff compare.md -

The second form reads the combined column from another STA record of this
repository (and checks it against NETLIST, a path inside the repository), so a
re-run is compared with the archived table rather than re-reading the archive.

The table code, probe row definitions and netlist-hash check are those of
../20261228-tds-20ns/compare.py; only the columns differ. The repair and
adders columns are that record's STA records, re-read, not re-run.
"""
import importlib.util
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
OLD = HERE.parent / "20261228-tds-20ns"
spec = importlib.util.spec_from_file_location("compare_264", OLD / "compare.py")
base = importlib.util.module_from_spec(spec)
spec.loader.exec_module(base)

repair, adders = base.VARIANTS[2], base.VARIANTS[3]

if __name__ == "__main__":
    if len(sys.argv) not in (1, 3):
        sys.exit("usage: compare.py [STA_RECORD NETLIST]")
    record, netlist = sys.argv[1:] or (
        "20261229-tds-20ns-combined",
        HERE / "combined/npu_top_preplacement.aliasfix.v.gz")
    base.VARIANTS = (repair, adders, (
        record, "combined<br>20 ns + both", Path(netlist).resolve()))
    sys.exit(base.main())
