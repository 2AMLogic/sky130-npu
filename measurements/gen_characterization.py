#!/usr/bin/env python3
"""Render measurements/characterization.md from the committed records.

    python3 measurements/gen_characterization.py          # rewrite the report
    python3 measurements/gen_characterization.py --check  # exit 1 if it is stale

Every number is read from a record. Verdicts that depend on a number or a
status are computed here; the rest of each row's wording is fixed text to be
reviewed by hand (see the checklist at the end of the report).
"""
import gzip
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REPORT = "measurements/characterization.md"
ROUTE = "layout/records/20261229-spot-wide-west-channel"
STA = "layout/sta/records/20261230-post-route-nom"
FUNC = "verification/records/20261230-functional-verification-n8/functional-verification.json"
RUN8 = "verification/records/20261229T074316Z-c7c30806/record.json"
RUN4 = "verification/records/20261229T074423Z-292ac774/record.json"
DRC = f"{ROUTE}/drc.json"
LVS = "layout/records/20261230-lvs/lvs.json.gz"
METRICS = f"{ROUTE}/npu_top_route_metrics.json"
PAR = f"{ROUTE}/par.json"
SIGNOFF = "manifests/sky130-npu.signoff.json"
LOCK = "reuse.lock.json"
CORNERS = ["ss_100C_1v60", "tt_025C_1v80", "ff_n40C_1v95"]
WORKLOADS = ["mm-smoke", "mm-fc", "conv-3x3-a", "conv-3x3-edge"]
GROUPS = ["sequential", "combinational", "clock"]

used = {}  # path -> sha256 of every input read


def require(ok, what):
    if not ok:
        sys.exit(f"gen_characterization: {what}; the report's wording needs review")


def digest(path):
    used[path] = hashlib.sha256((ROOT / path).read_bytes()).hexdigest()
    return used[path]


def load(path):
    digest(path)
    data = (ROOT / path).read_bytes()
    return json.loads(gzip.decompress(data) if path.endswith(".gz") else data)


def link(path, text):
    return f"[{text}](../{path})"


def table(head, rows):
    lines = [head, ["---"] * len(head), *rows]
    return "\n".join("| " + " | ".join(str(c) for c in r) + " |" for r in lines)


def render():
    used.clear()
    func, run8, run4 = load(FUNC), load(RUN8), load(RUN4)
    sta = {p: load(f"{STA}/sta-{p}ns.json") for p in (20, 40)}
    drc, metrics, par = load(DRC), load(METRICS), load(PAR)
    lock = load(LOCK)
    lvs = load(LVS)
    # Only the item 3, 4 and 5 grades are read; this file also grades item 8,
    # so it is deliberately left out of the hashed inputs.
    grades = {i["id"]: i for i in json.loads((ROOT / SIGNOFF).read_text())["items"] if i["id"]}

    # The records must describe the tree and the route they are quoted for.
    for name, run, n in ((RUN8, run8, "8"), (RUN4, run4, "4")):
        require(run["passed"] and run["failures"] == 0 and run["parameters"] == {"ARRAY_N": n},
                f"{name} is not a passing N={n} run")
        for src, sha in run["source_sha256"].items():
            require(digest(src) == sha, f"{src} changed since {name}")
    for s in func["environment"]["sources"]:
        require(digest(s["path"]) == s["sha256"], f"{s['path']} changed since {FUNC}")
    def_sha = "sha256:" + digest(f"{ROUTE}/npu_top.def.gz")
    for p, rep in sta.items():
        require(rep["provenance"]["input"]["content_hash"] == def_sha, f"{p} ns STA is for another DEF")
        require(rep["clock_targets"]["clocks"][0]["period_ns"] == p, f"{p} ns STA has another period")
    require(drc["provenance"]["input"]["content_hash"] == "sha256:" + digest(f"{ROUTE}/npu_top.gds.gz"),
            "DRC report is for another stream")
    with gzip.open(ROOT / f"{ROUTE}/npu_top.def.gz", "rt") as fh:
        banks = sum(1 for line in fh if "sky130_sram_4kbyte_1rw1r_32x1024_8 + " in line)
    require(banks == 4, f"routed DEF has {banks} 4 KB macros, expected 4")

    corner = {p: {c["corner"]: c for c in rep["corners"]} for p, rep in sta.items()}
    require(all(sorted(c) == sorted(CORNERS) for c in corner.values()), "corner set differs")
    tt_lib = next(p for p in lock["pins"] if p["name"] == "sky130-sram-macro-1rw1r-32x1024-8")
    views = tt_lib["views"]
    lib = {k: next(v for path, v in views.items() if path.endswith(k)) for k in
           ("_TT_1p8V_25C.lib", "_SS_1p6V_100C.lib", "_FF_1p95V_-40C.lib")}
    require(lib["_SS_1p6V_100C.lib"]["usable_for_signoff"] is False
            and lib["_FF_1p95V_-40C.lib"]["usable_for_signoff"] is False, "SS/FF SRAM view status changed")
    tt_sha = lib["_TT_1p8V_25C.lib"]["sha256"]
    for p in corner:
        for c in corner[p].values():
            require([m["content_hash"] for m in c["macro_liberties"]] == [f"sha256:{tt_sha}"],
                    "STA no longer uses the TT SRAM view everywhere")
            require(c["spef_annotation"]["annotation_complete"] is False, "annotation status changed")
            require(c["power_basis"]["activity_source"] == "engine_default"
                    and c["power_basis"]["parasitics"] == "spef_annotated", "power basis changed")
            require(c["electrical_checks"]["max_transition"]["violation_count"] > 0, "electrical status changed")

    def timing_ok(p, name, kind):
        c = corner[p][name]
        slack, count = ((c["worst_slack_ns"], c["setup_violation_count"]) if kind == "setup"
                        else (c["worst_hold_slack_ns"], c["hold_violation_count"]))
        return slack >= 0 and count == 0

    def word(p, name, kind):
        return "no violation (conditional)" if timing_ok(p, name, kind) else "**not met**"

    tests = {t["name"].split("/")[0]: t["status"] for t in func["tests"] if t["status"] != "skipped"}
    require(func["status"] == "pass" and func["failed_count"] == 0, "functional report does not pass")

    def passed(*names):
        require(all(tests.get(n) == "passed" for n in names), f"tests not all passing: {names}")
        return ", ".join(f"`{n[5:]}`" for n in names)

    f_link = link(FUNC, "RTL N=8")
    n4_link = link(RUN4, "RTL N=4")
    route_link = link(f"{ROUTE}/NOTES.md", "route")
    sta_link = link(f"{STA}/NOTES.md", "STA notes")
    met = "met (RTL simulation)"
    closed20 = all(timing_ok(20, c, k) for c in CORNERS for k in ("setup", "hold"))
    closed40 = all(timing_ok(40, c, k) for c in CORNERS for k in ("setup", "hold"))
    require(not closed20 and not closed40, "timing now closes")
    require(drc["status"] == "violations" and grades[3]["status"] == "unmet", "DRC grade changed")
    require(grades[4]["status"] == "met" and lvs["status"] == "match"
            and lvs["power_connectivity"]["status"] == "match", "LVS grade changed")
    require(lvs["provenance"]["input"]["content_hash"] == drc["provenance"]["input"]["content_hash"],
            "LVS report is for another stream")

    params = [
        ["`mac-array`: 8 / 4 / 16", f"RTL N=8 and N=4; layout N=8 only. N=16 not exercised",
         "target met in RTL simulation and routed; fallback RTL only; stretch **not exercised**",
         f"{f_link}, {n4_link}, {route_link}"],
        ["`operand-accumulator`: INT8 x INT8 to INT32", passed("test_requant_edges", "test_k_extremes"),
         met, f_link],
        ["`dataflow`: output-stationary", "Design property of the RTL; tests check its results, not the dataflow itself",
         "implemented (source review)", f"{link('rtl/npu_pe.v', 'PE')}, {f_link}"],
        ["`sram-banks`: 4 x 4 KB / 2 x 2 KB / 8 x 8 KB",
         f"4 macros of 4 KB in the routed DEF; N=4 simulated; 8 x 8 KB not exercised",
         "target present in routed layout (not signed off); fallback RTL only; stretch **not exercised**",
         f"{link(ROUTE + '/npu_top.def.gz', 'DEF')}, {n4_link}"],
        ["`sram-macro-port`: 1rw1r, 32-bit, byte mask", passed("test_partial_sel_bank_window"),
         "functionally met (RTL); macro timing **unverified** at SS/FF",
         f"{f_link}, {link(LOCK, 'reuse lock')}"],
        ["`operations`: GEMM, conv via im2col, bias, requantize, ReLU",
         passed(*("test_workload_" + w.replace("-", "_") for w in WORKLOADS)),
         "target and fallback operations met (RTL); stretch depthwise **not implemented**", f_link],
        ["`k-max`: 256", passed("test_k_extremes", "test_workload_mm_fc"), met, f_link],
        ["`host-interface`: Wishbone B4 classic slave, 32-bit",
         passed("test_register_readback_and_reset", "test_partial_sel_registers",
                "test_bus_error_denied_and_unmapped", "test_irq_level_and_gate") + "; no protocol checker",
         "tested behaviour met (RTL)", f_link],
        ["`signoff-clock`: 50 / 25 / 100 MHz at the slow corner",
         f"SS setup slack {corner[20]['ss_100C_1v60']['worst_slack_ns']} ns at 20 ns, "
         f"{corner[40]['ss_100C_1v60']['worst_slack_ns']} ns at 40 ns (same 8 x 8 route)",
         "50 MHz **not met**; 25 MHz **not met**; 100 MHz **not exercised**",
         f"{link(STA + '/sta-20ns.json', '20 ns')}, {link(STA + '/sta-40ns.json', '40 ns')}"],
        ["`numerical-correctness`: bit-exact vs golden model",
         f"{func['passed_count']} passed, {func['failed_count']} failed, {func['skipped_count']} skipped (N=4-only)",
         "met in RTL simulation; post-layout **unverified** (#47)", f_link],
        ["`signoff`: DRC + LVS clean, STA closed at every corner",
         f"DRC item 3 `{grades[3]['status']} / {grades[3]['reason']}` ({drc['violation_count']} violations); "
         f"LVS item 4 `{grades[4]['status']}` (gate level, `{lvs['status']}`, power `{lvs['power_connectivity']['status']}`; "
         "SRAM internals black-boxed, VNB not graded); "
         f"STA item 5 `{grades[5]['status']} / {grades[5]['reason']}`",
         "**not met**", f"{link(DRC, 'DRC')}, {link(LVS, 'LVS')}, {link(SIGNOFF, 'grades')}, {sta_link}"],
    ]

    corner_use = {"ss_100C_1v60": "setup signoff", "tt_025C_1v80": "informational", "ff_n40C_1v95": "hold signoff"}
    corner_gap = {"ss_100C_1v60": "SRAM view **unverified** (G1)", "tt_025C_1v80": "analytical SRAM view",
                  "ff_n40C_1v95": "SRAM view **unverified** (G2)"}
    corner_rows, timing_rows = [], []
    for name in CORNERS:
        bad = [f"{k} at {p} ns" for p in (20, 40) for k in ("setup", "hold") if not timing_ok(p, name, k)]
        corner_rows.append([f"`{name}`", corner_use[name],
                            "**not met**: " + ", ".join(bad) if bad else "no violation (conditional)",
                            corner_gap[name], f"{sta_link}"])
        for p in (20, 40):
            c = corner[p][name]
            timing_rows.append([f"`{name}`", p, c["worst_slack_ns"], c["setup_violation_count"], word(p, name, "setup"),
                                c["worst_hold_slack_ns"], c["hold_violation_count"], word(p, name, "hold")])

    fmax_rows = [[f"`{n}`", corner[20][n]["fmax_mhz"],
                  f"`fmax_mhz` of the {link(STA + '/sta-20ns.json', '20 ns report')}: setup only; "
                  "nominal SPEF, TT SRAM view, 0 ns I/O delays, electrical limits violated"] for n in CORNERS]

    elec_rows = []
    for name in CORNERS:
        e = corner[20][name]["electrical_checks"]
        elec_rows.append([f"`{name}`", e["max_transition"]["violation_count"], e["max_transition"]["worst_excess"],
                          e["max_capacitance"]["violation_count"], e["max_capacitance"]["worst_excess"]])

    die = metrics["design__die__area"]
    cells = metrics["design__instance__area__stdcell"]
    macros = metrics["design__instance__area__macros"]

    power_rows, diag_rows = [], []
    for name in CORNERS:
        for p in (20, 40):
            by = corner[p][name]["power_breakdown_mw"]["by_group"]
            total = sum(by[g]["total"] for g in GROUPS)
            power_rows.append([f"`{name}`", p, *(by[g]["total"] for g in GROUPS), f"**{total:.3g}**"])
            diag_rows.append([f"`{name}`", p, f"{by['macro']['internal']:.3g}",
                              f"{corner[p][name]['estimated_power_mw']:.6g}"])

    spec_wl = {"mm-smoke": "matmul M=8 K=64 N=8", "mm-fc": "matmul M=64 K=256 N=64",
               "conv-3x3-a": "conv 3x3, M=256 K=144 N=32", "conv-3x3-edge": "conv 3x3, M=196 K=72 N=20"}
    wl_rows, thr_rows = [], []
    for w in WORKLOADS:
        r8, r4 = run8["results"][f"workload:{w}"], run4["results"][f"workload:{w}"]
        for r in (r8, r4):
            require(r["mismatches"] == 0 and r["basis"] == "simulated", f"{w} record changed")
        for part in ("a.hex", "b.hex", "bias.hex", "expected_out.hex", "params.json"):
            digest(f"verification/workloads/{w}/{part}")
        wl_rows.append([f"`{w}`", spec_wl[w], "bit-exact, 0 mismatches (N=8 and N=4)",
                        r8["perf_cycles"], f"{r8['u_array']:.4f}", f"{r4['u_array']:.4f}", "**unavailable**"])
        thr_rows.append([f"`{w}`", f"{r8['u_array']:.4f}",
                         *(f"{64 * mhz * r8['u_array'] / 1000:.3f}" for mhz in (50, 25))])
    over = run8["results"]["overlapped_fill"]

    body = f"""# Characterization of `npu_top`, 8 x 8, sky130

<!-- Generated by measurements/gen_characterization.py. Do not edit by hand. -->

**The block does not meet its specification.** Timing fails at 20 ns and 40 ns,
DRC has violations, and the SRAM has no usable slow or fast timing view. The
RTL is bit-exact in simulation and the route matches its netlist in gate-level
LVS, with the SRAM internals not checked. Nothing here is measured
on silicon: figures are from simulation, static timing analysis (STA) or layout.

All layout, timing and power figures describe one route of the 8 x 8 array
({link(ROUTE + '/NOTES.md', 'record')}).

## Spec parameters (spec/npu.md section 1: target / fallback / stretch)

{table(["Row", "Result and conditions", "Verdict", "Evidence"], params)}

## Corners (section 7)

{table(["Corner", "Spec use", "Verdict", "SRAM coverage", "Evidence"], corner_rows)}

## Timing on the fixed route

Slack in ns. Nominal-RC extracted SPEF, propagated clock, no clock uncertainty,
0 ns input and output delays, no output load. **Every corner uses the TT
analytical SRAM Liberty** (sha256 `{tt_sha}`; OpenRAM {link(LOCK, 'commit and config')}).
`annotation_complete` is **false** everywhere. The 40 ns rows change only the
clock period; they are not an N=4 implementation.

{table(["Corner", "Period (ns)", "Setup slack", "Setup violations", "Setup", "Hold slack", "Hold violations", "Hold"], timing_rows)}

"No violation" is conditional on all of the above and is not closure.
{link(STA + '/sta-20ns.json', '20 ns report')}, {link(STA + '/sta-40ns.json', '40 ns report')}.

### Frequency estimates

**Closing Fmax is unverified.** Hold fails at every corner, which a slower clock
does not fix. These are setup-derived estimates, not achieved frequencies.

{table(["Corner", "Setup-derived MHz", "Source and assumptions"], fmax_rows)}

### Electrical limits (20 ns report)

With these violations the delays above are outside library characterization,
so the estimates are not bounds in either direction.

{table(["Corner", "Max-transition pins", "Worst excess (ns)", "Max-capacitance violations", "Worst excess (pF)"], elec_rows)}

## Area

One fixed layout, so these apply to all three corners
({link(METRICS, 'route metrics')}).

{table(["Die area (um2)", "Standard-cell area (um2)", "SRAM footprints, four (um2)"], [[f"{die:.0f}", cells, f"{macros:.0f}"]])}

## Power

**Logic-only estimate, not block power.** Sum of the `total` of the
`{"`, `".join(GROUPS)}` groups of `power_breakdown_mw.by_group` in the STA
reports, in mW. The `macro` group is excluded and `pad` is zero.
Activity: **OpenSTA defaults** (no SAIF or VCD). Parasitics: nominal SPEF.
Library coverage: the named corner's standard-cell Liberty.
**SRAM power and full-block power are unverified.**

{table(["Corner", "Period (ns)", *GROUPS, "Logic-only total (mW)"], power_rows)}

Diagnostic only: the reports' SRAM internal power and full-block totals are
physically implausible model output. Do not quote them as power.

{table(["Corner", "Period (ns)", "SRAM internal (mW)", "Reported block total (mW)"], diag_rows)}

The place-and-route power metric is not used: that run loaded no SRAM Liberty.

## Workloads and utilization (section 8)

Simulated (Icarus), cycle counts independent of clock and corner.
{link(RUN8, 'N=8 record')}, {link(RUN4, 'N=4 record')}.

{table(["Workload", "Shape", "Result", "PERF_CYCLES (N=8)", "U_array (N=8)", "U_array (N=4)", "U_e2e"], wl_rows)}

`U_e2e`, including host loads, is not recorded per reference workload. The only
recorded values are for the separate `overlapped_fill` test (N=8, {over['tiles']} tiles):
{over['u_e2e_overlapped']:.4f} overlapped and {over['u_e2e_serialized']:.4f} serialized.

### Throughput under assumed clocks

GMAC/s = 64 MACs x assumed clock x simulated N=8 `U_array`, compute only.
**Neither clock is achieved:** both fail timing at `ss_100C_1v60`. These are
arithmetic on an assumption, not performance of this layout.

{table(["Workload", "U_array", "GMAC/s if 50 MHz (assumed)", "GMAC/s if 25 MHz (assumed)"], thr_rows)}

## Open gaps

- Timing misses, electrical-limit violations and incomplete annotation ({sta_link}).
- SRAM slow and fast views, G1 and G2 ({link(LOCK, 'usable_for_signoff: false')}).
- DRC violations ({link(ROUTE + '/DRC.md', 'findings')}).
- LVS does not check SRAM internals or the VNB substrate tie ({link('layout/README.md', 'limits')}).
- No SDF-annotated gate-level simulation of the route (#47).
- SRAM and full-block power; activity from a workload; per-workload `U_e2e`.
- 16 x 16, 100 MHz, 64 KB and depthwise convolution are not exercised.

## Review checklist

1. `python3 measurements/gen_characterization.py --check` exits 0. It fails if
   this file differs from the records or an input hash below has changed.
2. Read the fixed wording in the parameter table and the gap list against the
   linked evidence; the generator cannot check prose.
3. When an input changes, rerun the generator, review the diff, then re-attest
   item 8 and regrade ({link('manifests/README.md', 'instructions')}).

## Inputs

"""
    inputs = table(["Input", "sha256"], [[link(p, f"`{p}`"), f"`{used[p]}`"] for p in sorted(used)])
    return body + inputs + "\n"


if __name__ == "__main__":
    text = render()
    out = ROOT / REPORT
    if sys.argv[1:] == ["--check"]:
        if not out.is_file() or out.read_text() != text:
            sys.exit(f"{REPORT} is stale: run python3 measurements/gen_characterization.py")
    elif not sys.argv[1:]:
        out.write_text(text)
    else:
        sys.exit(__doc__)
