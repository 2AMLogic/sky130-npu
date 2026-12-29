# 20261229-tds-20ns-combined -- arithmetic.adders and preplacement_repair in one 20 ns run

**Pre-route, netlist estimate, ideal clock, no wire-load model (net load is pin
capacitance only). No Fmax claim; not measured; not item 5 evidence.** The SRAM
macro is held at its TT view at every corner. A side record for #278, beside
[`../20261228-tds-20ns/`](../20261228-tds-20ns/NOTES.md) (#264). It selects no
netlist: `synth-request.json` and `current-netlist.sh` are unchanged.

**RTL synthesized: `0cfdfbb9cfe28d1eccb15a7925574edb6b66a75f`, not current
`main`.** This is the RTL #264 measured, so the columns are like for like. #281
has since changed the controller-to-array path, so nothing here describes the
current netlist.

## Result

The two remedies compose. The one request recovers both paths that each option
alone left open. At `ss_100C_1v60`, `acc_clr` is +14.776 ns (0 violating
endpoints) and the adder paths are those of `adders`.

[`compare.md`](compare.md) (all five rows, tt / ss / ff, violating endpoints in
brackets; `compare.py` reuses #264's `compare.py`, so the row definitions and
the netlist-hash check are the same, and `paths-probe.tcl` is byte-identical):

| ss, setup | repair | adders | combined |
|---|---|---|---|
| controller -> array (`acc_clr` among it) | +15.372 (0) | -22.947 (2048) | **+14.776 (0)** |
| into `out_word`, single-cycle | -21.735 (32) | +1.150 (0) | **+1.150 (0)** |
| into `t_q`, single-cycle | -6.364 (41) | +2.271 (0) | **+2.271 (0)** |
| into `p_q`, single-cycle | -2.826 (26) | -0.180 (1) | **-0.180 (1)** |
| into `out_word`, any launch (`act_shift`, static) | -24.327 (32) | -5.204 (32) | -5.135 (32) |

tt and ff: no violating endpoint in any row. Hold is clean at all three
corners.

## What still misses at ss

**One single-cycle endpoint:** `u_rq` `t_q[1][1]` -> `p_q[1][46]` (the
`t_q * mult` multiplier), arrival 19.890 ns, slack -0.180 ns. It is the same
figure as on `adders`; neither remedy reaches it, and wire delay will not
improve a pre-route number.

**Static launches** (controller per-tile registers, not single-cycle per the
[2026-12-25 record](../../../../layout/sta/records/20261225-pre-route-3corner-20ns/NOTES.md)),
in the "any launch" figures only:

| Launch -> capture | Worst ss slack (ns) | Violating endpoints |
|---|---|---|
| `act_shift[0]` -> `out_word` | -5.135 | 32 |
| `act_mult[3]` -> `p_q[2][46]` | -0.718 | 2 |

Including them, `out_word` goes from +1.150 (0) to -5.135 (32) and `p_q` from
-0.180 (1) to -0.718 (2). `ctrl_rq` (-5.135, 34) and the whole-design ss worst
slack are these two.

**Proposed for spec review, not applied:** a multicycle exception from
`act_shift`, `act_mult` and `act_relu` into the requantizer. The 2026-12-25
record argues from the RTL that these cannot change under a tile in flight; a
review would have to ratify that, and fix the cycle count, against the RTL in
use at the time. No constraint is added or relaxed here. An exception would not
touch the -0.180 ns single-cycle miss.

## Request, netlists and the export correction

`combined-request.json` is #264's `adders-request.json` plus the
`preplacement_repair` block of its `repair-request.json` (`max_fanout` 16,
`structural_fallback`), `outputs.dir: combined`. The blackbox is listed in
`sources` for klayout-tools#11766. klt 0.10.14 through `uvx`; other versions in
`tool-versions.txt`; hashes of the uncompressed text in `sha256.txt`.

| File under `combined/` | What | sha256 |
|---|---|---|
| `npu_top_synth.v` | mapped, before repair; byte-identical to #264's `adders` netlist | `c2a07c6c...` |
| `npu_top_preplacement.v.gz` | repair export as written; **42 undriven bits** | `399b0930...` |
| `npu_top_preplacement.original.v.gz` | klt's comparison baseline; same 42 bits | `22a98711...` |
| `npu_top_preplacement.aliasfix.v.gz` | **the netlist evaluated here** | `a95a320d...` |

The export has the defect #264 found (klayout-tools#11770): `h_wdata[31:0]`
and `h_word[9:0]` have no driver. `repair-alias.sh` adds the two `assign`s and
changes nothing else; `undriven.py` (#264's) then reports 0 undriven load bits
in 70 012 (`undriven.txt`). The export-as-written was not simulated here.

The repair inserts 217 `buf_12` on 67 nets (3 296 sinks) and resizes no driver.
klt's own mapped-versus-repaired proof is **inconclusive** (60 s timeouts); the
export is published on its `connectivity` and `scope` checks.

**Equivalence** (`equiv/cec/cec.log`): #264's `cec.py`, flat, proves the
evaluated netlist equivalent to #264's `adders` netlist (4 712 flip-flops), and
rejects the `--mutate` control. #264 proved `adders` equivalent to its
historical baseline. A direct flat proof against that baseline was started and
stopped without a verdict.

## Area

`area.txt`, by #264's `area.sh` (standard cells only; the macro counts 0):

| Netlist | Area (um^2) | Against #264 baseline 566 677.24 |
|---|---|---|
| repair | 557 902.57 | -1.55 % |
| adders | 546 128.78 | -3.63 % |
| **combined** | **550 472.95** | **-2.86 %**; +4 344.17 over adders (the buffers) |

## Reproduce

Run from the repository root of this record, in one shell. Every step reads the
previous step's fresh output, not the archive, and stops on a difference.

```sh
set -eo pipefail
R=rtl/synth/records/20261229-tds-20ns-combined
B=$(mktemp -d)/base278
NEW=my-repro-id                   # a layout/sta record id that does not exist
git worktree add --detach "$B" 0cfdfbb9cfe28d1eccb15a7925574edb6b66a75f
mkdir -p "$B/$R"
cp $R/combined-request.json "$B/$R/"
(cd "$B/$R" && uvx --from klayout-tools==0.10.14 klt synthesize combined-request.json --pdk sky130A --format json)

# Fails unless the fresh export and the corrected netlist have the recorded hashes.
$R/repair-alias.sh "$B/$R/combined/npu_top_preplacement.v" $R/combined/repro.aliasfix.v.gz
gzip -dc $R/combined/repro.aliasfix.v.gz > $R/combined/repro.aliasfix.v
./layout/sta/run.sh --netlist $R/combined/repro.aliasfix.v --record $NEW

# The fresh STA against the archived table, then against every archived probe row.
python3 $R/compare.py $NEW $R/combined/repro.aliasfix.v | diff $R/compare.md -
rows() { grep -P '^(PROBE|SPLIT|BLOCK|DEST|LIVE|LIVEDEST|GROUP)\b' "layout/sta/records/$1/probe-$2.txt"; }
for C in tt_025C_1v80 ss_100C_1v60 ff_n40C_1v95; do
  diff <(rows 20261229-tds-20ns-combined $C) <(rows $NEW $C)
done

./rtl/synth/records/20261228-tds-20ns/area.sh $R/combined/repro.aliasfix.v
rm $R/combined/repro.aliasfix.v $R/combined/repro.aliasfix.v.gz
git worktree remove --force "$B"
```

The STA record is `layout/sta/records/20261229-tds-20ns-combined/`; its
`tool-versions.txt` carries the evaluated netlist's sha256.

## Gate-level suite

**Incomplete: no suite pass is claimed.** On the evaluated netlist 14 of the 15
eligible cases passed, 0 failed, 1 is skipped by design
(`test_requant_latency_matches_req_lat`, RTL-only), and
**`test_workload_conv_3x3_a` has no result**: it was started and stopped by hand
because it could not finish inside the work session's time limit.

The suite is that of `0cfdfbb` (16 cases), so it matches the RTL; `main` has
added cases since. It was **not** one unfiltered run: each case is its own
`verification/runner.py` invocation (`TESTCASE`), two at a time on a loaded
shared host, so there are 14 `record.json` files under `gl/<case>/`, each with
`source_sha256` `a95a320d...`, `failures: 0`, `NPU_SEED` 2370247714. Icarus
13.0, cocotb 2.0.1, zero-delay `sky130_fd_sc_hd` models, the pinned macro model
with `VERBOSE` 0. `sources_dirty` is true because the netlist was copied,
untracked, into the detached worktree.

| Passed | `workload_mm_smoke`, `workload_mm_fc`, `workload_conv_3x3_edge`, `requant_edges`, `k_extremes`, `back_to_back`, `reset_mid_run`, `errors_write_nothing`, `constrained_random`, `bank_window_does_not_alias_bias`, `bus_error_denied_and_unmapped`, `soft_reset_mid_run`, `irq_level_and_gate`, `overlapped_fill` |
|---|---|
| Failed | none |
| Skipped | `requant_latency_matches_req_lat` |
| No result | `workload_conv_3x3_a` |

`gl/progress.txt` is the run history, including the hand stops. One of them
needs stating: a queueing error of mine started `workload_conv_3x3_edge` a
second time on the same log and build directory, and both were killed at 14:14.
That run printed a FAIL summary at the moment of the kill, with no assertion
and no `record.json`
(`gl/interrupted/workload_conv_3x3_edge-killed-1414.log.gz`, padding removed).
The case passed when rerun alone. An earlier `workload_mm_fc` was also stopped
before a result and later rerun to a pass.

**Negative control: caught.** `check_mutation_gl.sh` on the evaluated netlist
inverted the driver of `rq_word[0]`; `mm-smoke` failed with row 0 col 0 got 18
want 19 (`gl/mutation.log`).
