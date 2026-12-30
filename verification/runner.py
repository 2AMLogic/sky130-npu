#!/usr/bin/env python3
"""cocotb + Icarus runner. Parameter-driven; nothing here names a DUT.

Defaults run the bit-exact suite against ``npu_top`` at ARRAY_N=8. Every
default can be overridden by an argument or an environment variable, so a
stamped copy needs no edits:

  python verification/runner.py
  python verification/runner.py --param ARRAY_N=4
  python verification/runner.py --toplevel mydut --sources rtl/a.v rtl/b.v \
      --param WIDTH=16 --test-module test_mydut

Each run adds one record under ``verification/records/`` (append-only, see the
README there) and exits non-zero if any test failed.
"""

import argparse
import hashlib
import json
import os
import random
import re
import subprocess
import sys
import uuid
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path

import cocotb
from cocotb_tools.runner import get_runner

HERE = Path(__file__).resolve().parent
REPO = HERE.parent


def _dir(name, default):
    """A directory from the environment; relative values resolve against REPO."""
    return (REPO / os.environ.get(name, default)).resolve()


# The same file set and seam rule as rtl/sources.sh, which every shell entry
# point reads. This is the one deliberate second implementation of it -- a
# cocotb entry point must not need a shell -- and tests/test_source_list.py
# asserts the two agree, so this is not a claim taken on trust.
RTL_DIR = _dir("NPU_RTL_DIR", "rtl")
PDK_DIR = _dir("NPU_PDK_DIR", "rtl/pdk/sky130")
DEFAULT_SOURCES = [
    str(RTL_DIR / f"{f}.v")
    for f in ("npu_top", "npu_host", "npu_ctrl", "npu_banks", "npu_array",
              "npu_pe", "npu_requant")
] + [str(PDK_DIR / "npu_sram_bank.v")]


def parse_args(argv):
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    source_override = os.environ.get("HDL_SOURCES")
    p.add_argument(
        "--toplevel",
        default=os.environ.get("HDL_TOPLEVEL", "npu_top"),
        help="top-level HDL module (env HDL_TOPLEVEL)",
    )
    p.add_argument(
        "--sources",
        nargs="+",
        default=source_override.split() if source_override is not None else DEFAULT_SOURCES.copy(),
        help="HDL source files (env HDL_SOURCES, space-separated)",
    )
    p.add_argument(
        "--param",
        action="append",
        default=[],
        metavar="NAME=VALUE",
        help="top-level parameter, repeatable; also exported to the test env "
        "(env HDL_PARAMS, space-separated NAME=VALUE)",
    )
    p.add_argument(
        "--baked-param",
        action="append",
        default=[],
        metavar="NAME=VALUE",
        help="parameter already elaborated into the sources (a synthesized "
        "netlist has no parameters left): exported to the test env and "
        "recorded, but not passed to iverilog -P; repeatable",
    )
    p.add_argument(
        "--netlist",
        action="store_true",
        default=os.environ.get("HDL_NETLIST", "") not in ("", "0"),
        help="sources are a synthesized netlist: exported to the test env as "
        "NPU_NETLIST=1 and recorded as netlist_sources, so tests that read "
        "the behavioral hierarchy can skip themselves (env HDL_NETLIST)",
    )
    p.add_argument(
        "--define",
        action="append",
        default=[],
        metavar="NAME[=VALUE]",
        help="preprocessor define passed to iverilog as -DNAME[=VALUE], "
        "repeatable (env HDL_DEFINES, space-separated)",
    )
    p.add_argument(
        "--test-module",
        default=os.environ.get("TEST_MODULE", "test_bitexact"),
        help="Python test module under --test-dir (env TEST_MODULE)",
    )
    p.add_argument("--test-dir", default=os.environ.get("TEST_DIR", str(HERE / "tests")))
    p.add_argument("--records-dir", default=os.environ.get("RECORDS_DIR", str(HERE / "records")))
    p.add_argument("--build-dir", default=os.environ.get("BUILD_DIR", str(HERE / "sim_build")))
    p.add_argument(
        "--expect-icarus",
        default=os.environ.get("EXPECT_ICARUS", ""),
        help="fail unless `iverilog -V` mentions this version (env EXPECT_ICARUS)",
    )
    p.add_argument(
        "--testcase",
        default=os.environ.get("TESTCASE", ""),
        help="run only this test function (env TESTCASE)",
    )
    p.add_argument(
        "--seed",
        default=os.environ.get("NPU_SEED", ""),
        help="random-test seed, exported as NPU_SEED and recorded; drawn "
        "fresh when empty (env NPU_SEED)",
    )
    args = p.parse_args(argv)
    raw = args.param or (
        [] if args.baked_param else os.environ.get("HDL_PARAMS", "ARRAY_N=8").split()
    )
    args.params = dict(kv.split("=", 1) for kv in raw)
    args.baked = dict(kv.split("=", 1) for kv in args.baked_param)
    args.defines = args.define or os.environ.get("HDL_DEFINES", "").split()
    return args


def icarus_version():
    out = subprocess.run(
        ["iverilog", "-V"], capture_output=True, text=True, check=True
    ).stdout
    m = re.search(r"Icarus Verilog version [^\n]*", out)
    return m.group(0) if m else out.splitlines()[0] if out else "unknown"


def count_results(xml_path):
    """Executed cases and failures among them.

    A ``--testcase`` filter leaves the unselected tests in the XML as
    ``<testcase>`` elements with a ``<skipped>`` child; they never ran, so
    they are not counted (see verification/records/README.md).
    """
    tests = failures = 0
    for case in ET.parse(xml_path).getroot().iter("testcase"):
        if case.find("skipped") is not None:
            continue
        tests += 1
        if case.find("failure") is not None or case.find("error") is not None:
            failures += 1
    return tests, failures


def git(*cmd):
    out = subprocess.run(
        ["git", "-C", str(REPO), *cmd], capture_output=True, text=True
    )
    return out.stdout.strip() if out.returncode == 0 else None


def source_provenance(source_paths):
    """HEAD, the last commit touching the sources, and whether they are dirty.

    ``source_paths`` are relative to REPO.
    """
    # Sources outside the repo (a relocated layout) have no history here.
    rel = [p for p in source_paths if not p.startswith(os.pardir)]
    return {
        "rtl_commit": git("rev-parse", "HEAD"),
        "sources_last_commit": git("log", "-1", "--format=%H", "--", *rel),
        "sources_dirty": bool(git("status", "--porcelain", "--", *rel)),
    }


def sha256_file(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write_record(records_dir, record):
    now = datetime.now(timezone.utc)
    rid = uuid.uuid4().hex[:8]
    rec_dir = Path(records_dir) / f"{now.strftime('%Y%m%dT%H%M%SZ')}-{rid}"
    rec_dir.mkdir(parents=True, exist_ok=False)
    record = {"id": rid, "utc": now.isoformat(), **record}
    with open(rec_dir / "record.json", "x") as f:  # "x": never overwrite
        json.dump(record, f, indent=2, sort_keys=True)
        f.write("\n")
    return rec_dir


def main(argv=None):
    args = parse_args(sys.argv[1:] if argv is None else argv)
    version = icarus_version()
    if args.expect_icarus and args.expect_icarus not in version:
        sys.exit(f"Icarus mismatch: want {args.expect_icarus!r}, have {version!r}")

    seed = int(args.seed) if args.seed else random.SystemRandom().getrandbits(32)
    build_dir = Path(args.build_dir)
    build_dir.mkdir(parents=True, exist_ok=True)
    results_file = build_dir / "npu_results.json"
    results_file.unlink(missing_ok=True)

    runner = get_runner("icarus")
    runner.build(
        sources=[Path(s) for s in args.sources],
        hdl_toplevel=args.toplevel,
        parameters=args.params,  # baked params are not -P overrides
        build_dir=args.build_dir,
        build_args=["-g2012", *(f"-D{d}" for d in args.defines)],
        timescale=("1ns", "1ps"),
        always=True,
    )
    results_xml = runner.test(
        hdl_toplevel=args.toplevel,
        test_module=args.test_module,
        test_dir=args.test_dir,
        build_dir=args.build_dir,
        test_filter=args.testcase or None,
        extra_env={
            **args.params,
            **args.baked,
            "NPU_SEED": str(seed),
            "NPU_RESULTS_FILE": str(results_file),
            "NPU_NETLIST": "1" if args.netlist else "0",
        },
    )
    tests, failures = count_results(results_xml)
    passed = tests > 0 and failures == 0
    source_paths = [os.path.relpath(s, REPO) for s in args.sources]
    rec_dir = write_record(
        args.records_dir,
        {
            "toplevel": args.toplevel,
            "sources": source_paths,
            "source_sha256": {
                p: sha256_file(s) for p, s in zip(source_paths, args.sources)
            },
            "defines": args.defines,
            "parameters": {**args.params, **args.baked},
            "baked_parameters": sorted(args.baked),
            "netlist_sources": args.netlist,
            "test_module": args.test_module,
            "cocotb": cocotb.__version__,
            "simulator": version,
            "passed": passed,
            "tests": tests,
            "failures": failures,
            "seed": seed,
            "testcase": args.testcase or None,
            "results": (
                json.loads(results_file.read_text()) if results_file.exists() else {}
            ),
            **source_provenance(source_paths),
        },
    )
    print(f"record: {rec_dir}")
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
