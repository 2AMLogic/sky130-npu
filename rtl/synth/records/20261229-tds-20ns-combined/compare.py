#!/usr/bin/env python3
"""compare.py -- repair, adders and both together, by #264's table definitions.

    python3 compare.py > compare.md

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
base.VARIANTS = (repair, adders, (
    "20261229-tds-20ns-combined", "combined<br>20 ns + both",
    HERE / "combined/npu_top_preplacement.aliasfix.v.gz"))

if __name__ == "__main__":
    sys.exit(base.main())
