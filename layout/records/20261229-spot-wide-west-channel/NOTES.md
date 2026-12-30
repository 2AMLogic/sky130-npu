# Wider channel between banks 0 and 2, on Spot

**Status: routed, collected 2026-12-30. A routed GDS, DEF and netlist came
back with 0 detailed-route violations. Antenna violations are not repaired,
timing does not close at 50 MHz, and reproducibility is not yet checked.** See
[Result](#result).

This is attempt 3 under the operator ruling of 2026-12-28 on #43.

## What the last run showed to be wrong

In
[`20261229-spot-no-antenna-current-netlist`](../20261229-spot-no-antenna-current-netlist/NOTES.md)
global routing ended with total overflow 149. Every entry of its congestion
report lies by the corner where bank 0's north-east corner passes bank 2's
south-west corner: the throat of the 48.95 µm channel between them, and wires
cutting across the two footprints next to it.

## What changed in the request

| Field | Previous run | This run |
|---|---:|---:|
| Bank 2 `x_um` | 759.90 | 806.82 |
| Bank 3 `x_um` | 1560.10 | 1607.02 |

Both banks move east by 46.92 µm, so the channel between banks 0 and 2 grows
from 48.95 to 95.87 µm and the gap between banks 2 and 3 is unchanged. The
shift is three times 15.64 µm, a whole number of met1 to met4 pitches, so the
pins keep their place against the tracks. The integer-DBU check of the
track-aligned record
(`20261224-track-aligned-origins/pin-grid-exact.py`) reports 0 of 500 macro
pins off-grid at these origins.

The archived netlist has SHA-256
`51c59380425fe0f6614139636433fcaaf87c7f9974b03ce7eebad72c8e9fd856`,
matching [attempt 2's inputs](../20261229-spot-no-antenna-current-netlist/inputs.sha256).
The request keeps `max_antenna_repair_iterations: 0` and 32 threads. The
job pins klt 0.10.14, OpenROAD `26Q4-1310-g98c6045c72`, the `heavylong`
profile and a 14,400 s cap.

The archived request uses the LEF abstract for placement and routing and
supplies the full SRAM GDS for stream merge. KLayout reads the macro GDS as
165 cells with top cell `sky130_sram_4kbyte_1rw1r_32x1024_8`. Its bounding
box matches the LEF size of 699.89 × 677.565 µm. The four footprints cover
1.896884 mm² of the requested 2800 × 1491.6 µm die (45.42%).

## Where it runs

Submitted with `layout/batch.sh submit` from commit `834ac25a`
([batch-submit.json](batch-submit.json), job
`rs-20261229T144132Z-834ac25a-s00`). The shard is uploaded. Refusals are in
[batch-submit.log](batch-submit.log) and `launches` in the JSON.

```sh
./layout/batch.sh launch  --record 20261229-spot-wide-west-channel
./layout/batch.sh collect --record 20261229-spot-wide-west-channel --wait 600
```

## Result

The staged job `rs-20261229T144132Z-834ac25a-s00` was launched at 01:33 UTC
on 2026-12-30. The original submission was refused for shared fleet capacity;
then there were 24 explicit launch calls, of which 23 exited 75 and the 24th
succeeded
([batch-launch.log](batch-launch.log), `launches` in
[batch-submit.json](batch-submit.json)). It ran once (`retry_count` 0), finished `done`, exit 0,
after 2,520 s on an `m6i.8xlarge`
([batch-run.json](batch-run.json), [batch-status.json](batch-status.json)).
Collected with `./layout/batch.sh collect`.

### Routing

| Measure | Value |
|---|---:|
| Stage reached | `route` |
| Global routing total overflow | 0 |
| Detailed-route violations, iterations 0 / 1 / 2 / 3 | 76,124 / 57,523 / 54,955 / 9,399 |
| Detailed-route violations, final (iteration 14) | 0 |
| Routed wirelength | 2,925,462 µm |
| Vias | 511,294 |

The per-iteration counts are the `route__drc_errors__iter:*` entries of
[npu_top_route_metrics.json](npu_top_route_metrics.json). "0 violations" is
OpenROAD's detailed-route check, not a signoff DRC (#44), and neither is it an
LVS result (#45). klt inserts no metal fill and evaluates no density rule.

### Supplies

Each finding, by the stage that produced it:

- **Floorplan stage:** `unconnected_supplies.count` 0 and
  `crossed_supplies.count` 0 (the `floorplan` entry of `stages` in
  [par.json](par.json), and the
  [floorplan log](openroad-e2171a4c776e4470810213e905476217-stdout.log.gz)).
  The final envelope's `power` block repeats these counts; they were not
  measured again after routing.
- **After routing, on the routed DEF:** `power.macro_pg_pins.untouched` is
  empty, and the DEF binds `( * vccd1 )` on `VDD` and `( * vssd1 )` on `VSS`.

These are klt's connectivity and contact checks; LVS has not been run.

The floorplan log has 41 `PDN-0110` warnings (no via inserted between met4 and
met5 on `VSS`). Attempts 1 and 2 logged the same count. Whether any of them
matters is for LVS, ERC and IR analysis to show.

### Not clean

- **Antenna:** 615 violating nets (899 pins). This run does not repair them
  (`max_antenna_repair_iterations: 0`).
- **Timing** (estimated parasitics, `nom` interconnect corner, **no SRAM
  Liberty**): the request gives no `lib` for any macro, all four
  `macros[].lib` entries in [par.json](par.json) are null, and OpenROAD warns
  `ORD-2011` (the SRAM master has no liberty cell). Every slack below covers
  only the paths OpenROAD timed. Paths that need SRAM timing arcs were not
  analysed. At `tt_025C_1v80` worst setup slack is -0.131 ns and
  worst hold slack -0.097 ns. The route stage's headline figures are -0.126 ns
  setup, -0.098 ns hold, 5 setup and 5 hold violations. **The 50 MHz target is
  not met by this run.** The `ss` corners are far worse (-158 ns at
  `ss_n40C_1v28`); no corner sweep was optimised for.
- **Electrical limits:** 7,794 max-transition and 646 max-capacitance
  violations.

### Physical

Die 2800 × 1491.6 µm (4.176 mm²). The four SRAM footprints cover 1.897 mm²,
45.42% of the die. Macros are the LEF abstract for placement and routing and
the **full layout** in the stream: the GDS has one top cell, `npu_top`, with
four instances of `sky130_sram_4kbyte_1rw1r_32x1024_8` and its subcells.

The uncompressed GDS has SHA-256
`4d183960896c454ee5830e80b5aeb6e8b7cb86ea2e72a20b9085625edb0fdebb`
([tool-versions.txt](tool-versions.txt)); [npu_top.gds.gz](npu_top.gds.gz),
[npu_top.def.gz](npu_top.def.gz) and
[npu_top_routed.v.gz](npu_top_routed.v.gz) are committed beside the request and
envelope.

### Against the previous attempt

**Improved.** Attempt 2 stopped in global routing at overflow 149 with no
detailed routing; this run closed global routing and ended detailed routing at
0 violations. Netlist, macro views, klt, OpenROAD build and thread count are
the same. The runner image is not (`ami-0b9d55da80622d603` here,
`ami-0acb2e711dd62cf72` in attempt 2), which is a confound, though the change
made to the request is the one aimed at attempt 2's congestion.

### Still open for #43

*Update 2026-12-30: both items below are done. See
[the re-run's result](../20261230-spot-reproduce/NOTES.md#result) and
`manifests/attestations/item-2-klt01014-20261230.json`.*

- Collect the re-run of commit `834ac25a`, already launched (do not submit it
  again), and compare the stream hash:
  `./layout/batch.sh collect --record 20261230-spot-reproduce`
  ([its notes](../20261230-spot-reproduce/NOTES.md)).
- Attest and regrade T1 item 2. Not done here: reproducibility is unchecked.
