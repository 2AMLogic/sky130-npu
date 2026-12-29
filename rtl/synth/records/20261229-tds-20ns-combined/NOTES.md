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

```sh
git worktree add --detach /path/base278 0cfdfbb9cfe28d1eccb15a7925574edb6b66a75f
# copy combined-request.json into
# /path/base278/rtl/synth/records/20261229-tds-20ns-combined/, and there:
uvx --from klayout-tools==0.10.14 klt synthesize combined-request.json --pdk sky130A --format json
# then, from the repository root of this record:
R=rtl/synth/records/20261229-tds-20ns-combined
$R/repair-alias.sh
gzip -dc $R/combined/npu_top_preplacement.aliasfix.v.gz > $R/combined/npu_top_preplacement.aliasfix.v
./layout/sta/run.sh --netlist $R/combined/npu_top_preplacement.aliasfix.v --record <new-id>
./rtl/synth/records/20261228-tds-20ns/area.sh $R/combined/npu_top_preplacement.aliasfix.v
(cd $R && python3 compare.py)
rm $R/combined/npu_top_preplacement.aliasfix.v
```

The STA record is `layout/sta/records/20261229-tds-20ns-combined/`; its
`tool-versions.txt` carries the evaluated netlist's sha256.

## Gate-level suite

@GL@
