# layout

Place-and-route of `npu_top` (`ARRAY_N = 8`, four OpenRAM 4 KB macros).

- `par-request.json`: the `klt place-and-route` request. Macros A0/A1 (banks 0, 1)
  west, B0/B1 (banks 2, 3) north, per `spec/floorplan-sketch.md`; abstract LEF
  for placement, full GDS for stream merge. `macros[].instance` is a hierarchical
  path **into the netlist being routed**, so it is coupled to the synthesis record:
  the four paths here end in `genblk1.g_macro.u_macro`, the macro instance name in
  the netlist selected by `rtl/synth/current-netlist.sh`. A mismatch is loud, not silent — OpenROAD stops
  the floorplan stage with `[ERROR MPL-0020] Couldn't find a macro named ...`.
  Since the 2026-12-28 run the request also powers the macros
  (`power.global_connections` ties each macro's `vccd1`/`vssd1` to `VDD`/`VSS`,
  `require_connected_supplies` fails the floorplan stage if any is left off a
  net, and `macros[].halo` 2.0 µm gives `pdngen` a macro grid whose met4-to-met5
  stacks reach the rings), holds the macros to the routing grid
  (`macros[].require_pins_on_track`), applies the sky130hd platform's routing
  settings (`route_layer_adjustments` 0.2 on met1 to met5, clock nets on met3
  to met5) and runs OpenROAD on 32 threads, the `heavylong` instance's count.
- `run.sh`: cold-start runner (inputs staged into `layout/build/`). The record
  id, the pinned klt, the klt and PDK checks and the host-path scrub come
  from `flow/runner-lib.sh`, shared with the other flow runners. The netlist it
  stages is whichever record `rtl/synth/synth-request.json` points at, resolved
  by `rtl/synth/current-netlist.sh` — no record id is written down here.
  `./layout/run.sh --record ID` copies the result to `records/ID/` (append-only;
  failed runs are recorded too): request, envelope, stage logs, route metrics
  and, when emitted, the raw GCell congestion report and detour metrics.
  `inputs.sha256` hashes the request, staged netlist, macro LEF and
  uncompressed macro GDS. The runner checks the OpenROAD version against
  `flow/toolchain.json` before staging inputs (the host lane's docker build,
  or the fleet image's on the batch lane). The record's
  `tool-versions.txt` names the netlist it routed and its sha256.
- `supply-continuity.py`: checks from the drawn met3 to met5 metal that each
  macro supply is one net across the four macros. Not LVS. It is one of the
  declared checks of the T1 item 2 attestation
  (`manifests/inventories/item-2.json`), which cites
  `records/20261229-spot-wide-west-channel/npu_top.gds.gz`, the first routed
  stream; `records/20261230-spot-reproduce/` reproduced it bit for bit.
- `lvs.sh`, `lvs/`: the gate-level LVS of the routed stream (T1 item 4); see
  [LVS](#lvs).
- [Structural power delivery](records/20261230-erc/NOTES.md) checks the two
  supply islands, their cell and SRAM pin aliases, and the n-well and
  substrate ties on the same stream (T1 item 11).
- `batch.sh` and `run-batch.sh`: the Spot lane. `./layout/batch.sh submit
  --record ID --issue N` archives the committed tree and runs `layout/run-batch.sh
  --record ID` on the fleet's heavy image as one `repo-script` job on the
  `heavylong` profile (32 vCPU, up to 8 h, `flow/toolchain.json` `batch`), so a
  route is cut off by neither a builder step's time limit nor the heavy
  profile's two hours. klt is the same pin (installed into the job's venv);
  OpenROAD is the image's own build (`.batch.openroad`), checked by `run.sh`.
  The job declares the record directory and the OpenROAD stage logs as outputs,
  so a run the job timeout cuts off still returns every line OpenROAD printed.
  `submit` writes `records/ID/batch-submit.json` (group, job id, commit,
  request digest); `./layout/batch.sh collect --record ID [--wait S]` reads
  it back, collects the shard and copies its files into `records/ID/`. A
  dispatch worker never runs the route itself: `run.sh` on a host lane is for
  short stages (`target_stage` probes), not for the full route, and it runs
  OpenROAD on at most `LAYOUT_HOST_THREADS` threads (default 2) whatever the
  request's `threads` says; the batch lane takes the request's own count.
  Run `python3 layout/test_batch.py` to check submission, relaunch and collection
  against local fixtures.
- The [post-route STA record](sta/records/20261230-post-route-nom/NOTES.md)
  times the item-2 DEF at 20 and 40 ns with nominal OpenRCX parasitics
  and a propagated clock. Slow-corner setup and hold at all three corners
  fail at both periods. The record includes the extraction replay for #47,
  per-corner reports for #48 and the slow/fast SRAM model gaps.
- `sta/run.sh`: standalone **pre-route** STA reads of the committed netlist
  (netlist mode, no DEF — `geometry_source: "netlist_estimate"`). `sta/run.sh`
  runs the pinned `klt sta` at the tt, ss and ff standard-cell corners, plus a
  direct OpenROAD probe per corner (`sta/paths-probe.tcl`, tabulated by
  `sta/breakdown.py`) for what `klt sta` cannot report: the macro / other
  slack split, and fanout and load per net on the controller and requantizer
  paths (from/to selection gap filed at klayout-tools#5754). The macro stays at
  its TT view at every corner, so macro paths at ss and ff are not graded.
  Informational readings, never closure: ideal clock, no wire-load model,
  analytical macro delay model. The probe
  also tabulates each block-to-block set (`BLOCK`, the controller-to-array set
  among them) and the requantizer per destination register from single-cycle
  launches only (`LIVEDEST`: every flop but the controller's per-tile
  `act_shift`, `act_mult`, `act_relu`). With no argument the runner times the
  netlist `current-netlist.sh` resolves; `--netlist PATH` times one named file
  instead (a side measurement, recorded by path and sha256), and the runner
  fails if a probe path group comes out empty.
  - `sta/records/20261225-pre-route-3corner-20ns/`: tt / ss / ff, 20 ns. At ss
    the cycle misses by up to 22.07 ns: the control-to-array paths from load
    (one net with fanout 320), the requantizer paths from logic depth. See that
    directory's `NOTES.md`.
  - `sta/records/20261228-tds-20ns-{target,repair,adders}/` covers the #264
    side netlists synthesized from the pre-#265 RTL. The three runs used
    a 20 ns target alone, with `preplacement_repair`, and with
    `arithmetic.adders`. The controller-to-array readings predate the
    accumulator clear pipeline added in #281. [Comparison and verdict](../rtl/synth/records/20261228-tds-20ns/NOTES.md).
  - `sta/records/20261114-pre-route-tt-20ns/`: first read, tt, 20 ns.
    Headline: 20 ns does **not** close (worst slack -0.984 ns, 1984 setup
    violations, hold clean) but the binding path is control-to-array — zero
    macro pins in the violator set. Macro read access time 0.335 ns; worst
    macro-pin slack +16.21 ns in / +8.77 ns out; `dout` launches on `clk0`'s
    **falling edge**, so the wide read buses have a half-cycle (10 ns)
    budget. See that directory's `NOTES.md`.
- `records/20261107-route-congestion/`: first attempt. **Not routed**: reaches
  CTS, global routing fails with `GRT-0116`. No routed GDS is committed and
  T1 item 2 is not cited. See that directory's `NOTES.md`.
- `records/20261111-*`: floorplan iterations (orientation, channel width, halo,
  wider channel). None routes; lowest unverified reading is 3229 global-routing
  congestion cells (counts not re-derived, logs not committed) (`20261111-wider-channel`, which `par-request.json` held until the 2026-12-22 retry).
  Halo and placement density cannot be set through the klt 0.8.0 request.
- `flow/runner-lib.sh` reads the klt pin from `flow/toolchain.json`.
  Version 0.10.8 adds a checked detour when global routing encounters a
  zero-capacity GCell edge.
- `records/20261111-klt091-*`: the same floorplan under klt 0.9.1, with
  **sourced** counts (OpenROAD logs and route metrics committed). Baseline 3229
  congestion cells; `placement_density` 0.45 gives 4383 and 0.75 gives 6096
  (both worse than the 0.6 default). Halo is unusable on this netlist
  (`PDN-0217`, klayout-tools#5302). Still no routed GDS.

- The [klt 0.9.2 wider-channel baseline](records/20261120-klt092-baseline/NOTES.md)
  reached global routing and stopped at `GRT-0116` with total overflow 3,229.
  The worst 20 GCell centers are inside bank 0 (12) and bank 1 (8). This run
  uses the `20261115-sky130-hd` netlist. `layout/par-request.json` held this
  baseline until the 2026-12-22 retry; the frozen request stays in that record.

- `records/20261111-macro-pin-geometry/`: analysis, no run. The macro LEF puts
  port 0 data pins (`din0`, `dout0`) on the south edge and port 1's data output
  (`dout1`) on the north edge (address pins are split per bit, see the
  record), and both ports carry array traffic, so no orientation faces both
  at the logic. Also
  gives the die/SRAM fraction (macros 1.9 mm^2, 48 % of the 3.95 mm^2 die).

- `records/20261111-sandwich/`: the attempt from the 2026-11-11 decision in #43:
  logic band between a bottom macro row (MX) and a top row (R0), die 1520 x 1950
  um (macros 64 % of the die). **Not routed**: `GRT-0116`, 33110 total overflow
  (met2 23282, met1 6871, met4 1780). No routed GDS; item 2 stays unmet.
  The exact klt 0.9.1 request is preserved in that record.

- `records/20261219-klt092-keepout-5/`: the matched keep-out measurement that
  klayout-tools#5313 left open. The baseline request with `macros[].keepout`
  5 um on all four macros and nothing else changed. **Not routed**:
  `GRT-0116`, total overflow 3,366 against the baseline's 3,229 (met2 +205,
  met3 -40, met4 -31, met1 +3). Keep-out **worsened** overflow. About 97 %
  of the units in the raw keep-out report sit in zero-capacity GCells
  inside the two west bank footprints. Of the 3,282 in-footprint units,
  3,009 (91.7 %) come from cells naming only bank 0, 24 from cells naming
  both west banks, and three from cells naming only the clock.
  The record holds the request, logs, route metrics and raw congestion
  report, with the script that attributes the report. No routed GDS; item 2
  stays unmet.

- `records/20261219-klt092-baseline-rerun/`: the same-host control for that
  comparison. The committed request, run once more; identical to the
  2026-11-20 baseline (byte-identical congestion report, 3,229).

- The [klt 0.10.8 routing retry](records/20261221-klt0108-blocked-gcell/NOTES.md)
  reproduced the baseline's 3,229 overflow. Klt identified 3,161 blocked
  edges across 56 nets and rejected its CUGR detour for fractional overflow.
  The run ended before detailed routing. T1 item 2 remains unmet.

- The [eight-row west-channel retry](records/20261222-west-channel-8row/NOTES.md)
  moved bank 1 north by 40.8 um, which widened the channel between the two
  west banks from two GCell rows to eight and grew the die to 2800 x 1450.8 um.
  FastRoute overflow fell from 3,229 to 133, and no overflow record remains in
  that channel, in bank 1 or on bank 1's nets. **Not routed**: `GRT-0116`, with
  the remainder at bank 0's south edge, 12 um above the die boundary. Klt
  rejected its CUGR detour and detailed routing did not start.
  `layout/par-request.json` now holds this floorplan. T1 item 2 remains unmet.

- The [west banks moved north](records/20261224-west-banks-north/NOTES.md)
  by 40.8 um together (operator ruling `r49-q61` on #43), so bank 0's south
  edge has seven GCell rows to the die edge; the die is 2800 x 1491.6 um and
  the eight-row channel is kept. **Global routing closes: overflow 0, against
  133.** Detailed routing ran for the first time and did not finish in one
  builder step (one OpenROAD thread, 53 min for 70 % of its first iteration).
  202 of the 500 macro terminals are off the routing-track grid at these
  origins (`DRT-0418`); the record's `pin-grid.py` reproduces that list and
  finds all-on-grid origins at most 0.18 um away on either axis. Pin access
  still reported no macro pin without an access point, so the effect on routing
  is untested. No routed GDS; item 2 stays unmet. `layout/par-request.json` now holds this floorplan.

- The [track-aligned origins run](records/20261224-track-aligned-origins/NOTES.md)
  (operator ruling `r49-w05` on #43) moved each bank by at most 0.18 um on
  either axis to the nearest origin with all 125 pins on OpenROAD's
  routing-track grid, and ran OpenROAD on two threads. **Global routing
  closes: overflow 0. No macro terminal is off the routing grid** (`DRT-0418`
  202 to 0). Detailed routing completed two optimization iterations for the
  first time on this block, 108,986 violations after the first and 80,336
  after the second at about 35 to 39 minutes each, and was stopped 13 minutes
  into the third. No routed GDS; item 2 stays unmet. The record's
  `pin-grid-exact.py` is the pin-on-track check in integer DBU; the previous
  record's float model cannot decide a pin whose edge lies on a track.
  `layout/par-request.json` now holds these origins and `threads: 2`.

- The [macro-power run on Spot](records/20261228-spot-macro-supply/NOTES.md)
  is the first under the operator ruling of 2026-12-28 on #43 (attempts run
  on Spot until the wiring completes). klt 0.10.14 ties each macro's
  `vccd1`/`vssd1` to `VDD`/`VSS` and fails the floorplan stage if any supply
  pin is left off a net; a 2.0 µm `macros[].halo` gives `pdngen` a macro grid
  whose met4-to-met5 stacks reach the rings (the record's `host-probe/` shows
  every ring touched on the DEF written at `place`, and why `pg_pin_stubs`
  cannot reach the inner one); `macros[].require_pins_on_track` holds the
  origins to the routing grid; `route_layer_adjustments` 0.2 and clock nets
  on met3 to met5 are the sky130hd platform's routing settings, absent from
  every earlier record; 32 threads. It ran as one `repo-script` job on the
  `heavylong` profile with OpenROAD `26Q4-1310-g98c6045c72`, the image's
  build. The job hit its eight-hour cap and returned stage logs. The first
  detailed-route call reached 0 violations after iteration 16. The longer
  log for the re-route after antenna repair ended at 40% of iteration 11 with
  52,816 violations.

- The [first no-re-route job](records/20261229-spot-no-antenna-reroute/NOTES.md)
  was staged on the December 28 netlist and never launched. It is superseded.
- The [no-re-route run on the current netlist](records/20261229-spot-no-antenna-current-netlist/NOTES.md)
  sets `max_antenna_repair_iterations: 0` and uses the
  [December 29 synthesis record](../rtl/synth/records/20261229-sky130-hd/).
  Global routing ended with total overflow 149 (zero in the previous run).
  All 79 entries in the congestion report lie at the corner between banks 0
  and 2. Detailed routing never ran.
- The [wider west channel run](records/20261229-spot-wide-west-channel/NOTES.md)
  moves banks 2 and 3 east by 46.92 µm, widening that channel from 48.95 to
  95.87 µm with every macro pin still on the routing grid.
  `layout/par-request.json` holds these origins. **It routed**: global
  overflow 0, 0 detailed-route violations, and a committed GDS, DEF and
  netlist with the macro supplies tied to `VDD`/`VSS` (klt's checks, not LVS).
  615 antenna-violating nets are unrepaired, the 50 MHz clock does not close
  (-0.13 ns setup at TT, estimated parasitics, over the timed paths only: the
  run loaded no SRAM Liberty, so paths needing SRAM timing arcs were not
  analysed). A [re-run of the same commit](records/20261230-spot-reproduce/NOTES.md)
  reproduced the stream byte for byte. T1 item 2 grades `met` on that stream.

The imported Liberty for the macros is TT-only analytical (`reuse.lock.json`).
`layout/par-request.json` does not pass it to place and route.

## Routed block DRC

**T1 item 3 is unmet.** On the committed item 2 stream, `klt drc` 0.10.14
with the native `sky130A_mr.drc` deck reported **1,153 hierarchical markers**.
They include 22 implant-spacing markers in the OpenRAM periphery, 1,128 via3
markers at the macro supply rings, and three floating-met2 markers. The input
and deck hashes passed the freshness check. [Block DRC envelope](records/20261229-spot-wide-west-channel/drc.json)
and [rule counts, coordinates and commands](records/20261229-spot-wide-west-channel/DRC.md).

The cited envelope records the following `coverage` fields.

```json
{
  "layers_in_stream_without_rules": [],
  "rules_skipped": [],
  "deck_scope": []
}
```

Klt leaves these lists empty for external deck scripts. The deck emitted
all 261 expected rule categories with FEOL, BEOL, off-grid, seal and
floating-metal checks enabled. It read the full GDS hierarchy of all four
banks with `sram_exclude=false` and no waivers. Its core-specific rules use
the `areaid:ce` marker (81/2). Its `nwell.6` rule always filters out nwell
from cells matching `*sky130_sram_*kbyte_*`, including these banks.
This deck does not check antenna or metal density. The route record reports
615 unrepaired antenna-violating nets.

## LVS

[`records/20261230-lvs/`](records/20261230-lvs/) compares the committed routed
stream `records/20261229-spot-wide-west-channel/npu_top.gds.gz` with that run's
post-route netlist, using klt 0.10.14 (engine `klayout`, sky130 deck,
`reference.form: gate-level-verilog`):

- `status: match`, 0 errors.
- `power_connectivity.status: match`, 0 findings, against declared nets:
  `VPWR`, `VPB` and `vccd1` on `VDD`; `VGND` and `vssd1` on `VSS`.

```sh
./layout/lvs.sh check  --record 20261230-lvs   # re-hash the report's inputs
./layout/lvs.sh submit --record ID             # rerun on Spot (about 2 h)
./layout/lvs.sh collect --record ID --wait 600
```

`check` needs the pinned PDK. `run`/`submit` write a new record; they never
overwrite one.

### How the macro and the cells are treated

- Every `sky130_fd_sc_hd__*` cell is a black box with pins from its own labels.
- `sky130_sram_4kbyte_1rw1r_32x1024_8` is a black box too: 127 pins from the
  labels in its GDS, 4 instances (`abstracted_cells` in the report). Its pin
  order for the reference is [`lvs/sram-pins.spice`](lvs/sram-pins.spice),
  the `PIN` names of the committed LEF.
- **The macro's internals are not LVS-checked here.** Its own standalone run is
  `flow/sram/records/20261225-drc-lvs-4kb`; read that record for its result.

### Where the macro supplies are graded

In `lvs.json.gz`, `power_connectivity.power_pins` includes `VCCD1` and `VSSD1`,
`power_pins_derivation.libraries` lists them under the macro, and
`unchecked_expected_pins` is empty. The report does not list instances for a
clean pin, so `control.json` is the negative control: the same compare with the
two macro expectations swapped. It reports `power.unexpected_pin_net` on all
four SRAM instances, on both pins.

### Warnings and limits

`mismatches[]` has 5 entries, all warnings; `warnings[]` is empty.

| Category | What it says |
|---|---|
| `topology` (3) | Device classes `nfet`, `pfet` and `pnp` have no counterpart; no device of any was extracted. |
| `topology.power_only_pruned` | `fill_1`, `fill_2`, `fill_4`, `fill_8` and `tapvpwrvgnd_1` were removed before the signal compare. Their supply pins were graded first. |
| `topology.top_level_pins_anchored` | 50 top-level pin names were used as anchors. |

- **42 input ports are not anchored by name** (`pin_set_difference`): the
  netlist aliases them to an internal net, and the layout carries that name.
  `port-aliases.txt` records that each matched the net of its alias name.
- The layout side promotes every named net to a pin, so
  `pin_set_difference.layout_only_pins_count` is large (69,461). It does not
  affect the verdict.
- `power_pins_derivation.corroborated` is `false`: the macro is its library's
  only master. Its supply set is exactly `vccd1`/`vssd1`, and both are declared
  and checked.
- **`VNB` is not graded** (no layout instance resolves it), so the substrate
  tie is not verified. `VPB` is graded.
- `body_verification` is `unchecked`: no transistor is extracted.
- Each pin is probed at one labelled access point. This is pin-to-net
  connectivity, not rail continuity, IR drop or electromigration (#50).
- `ignored_layers` lists 22 layer/datatype pairs the deck does not read.
- `klt signoff` reports the citation's `reference_drift` as `unverifiable`:
  the netlist is committed gzipped and klt reads it unpacked. `inputs.sha256`
  ties the unpacked bytes to the `.v.gz`, and `lvs.sh check` verifies both.
