# Track-aligned SRAM origins on two threads: detailed routing completes two iterations and does not finish

**Global routing closes again with zero overflow, no macro terminal is off
the routing grid any more, and detailed routing gets further than on any
earlier run and still does not finish.** All 500 macro terminals are on
OpenROAD's routing-track grid at these origins (`DRT-0418`: 202 in the
previous run, 0 here). Detailed routing completed its first two optimization
iterations, the first time an iteration has completed on this block: 108,986
violations were left after the first and 80,336 after the second, at about 35
to 39 minutes an iteration on two threads. I stopped it 13 minutes into its
third iteration, 103 minutes into the run. No routed GDS, DEF or netlist was produced, and T1 item 2 remains unmet.
[Error envelope](par.err)

This is the one run authorized by the operator ruling of 2026-12-23 on #43
(round `20261223-r49`, `r49-w05`, option a). The single invocation was
`./layout/run.sh --record 20261224-track-aligned-origins`, with the request
committed at `5837430`. It ran from 09:17 to 11:00 UTC on
2026-12-24, 103 minutes in all.

## What changed in the request

| Field | Previous run | This run | Shift (µm) |
|---|---:|---:|---:|
| Bank 0 `x_um`, `y_um` | 11, 52.8 | 11.06, 52.80 | +0.06, 0 |
| Bank 1 `x_um`, `y_um` | 11, 786.6 | 11.06, 786.68 | +0.06, +0.08 |
| Bank 2 `x_um`, `y_um` | 760, 712 | 759.90, 712.18 | −0.10, +0.18 |
| Bank 3 `x_um`, `y_um` | 1560, 712 | 1560.10, 712.18 | +0.10, +0.18 |
| `threads` | absent, so 1 | 2 | |

Nothing else differs from the west-banks-north request: the 8 × 8 netlist, the
20 ns clock, seed 1, the 2800 × 1491.6 µm die, four R0 macros, no halo and no
keep-out. The staged netlist and both macro views hash the same as in that
record. Every shift is within the 0.2 µm the ruling allows on either axis.
[Request](par-request.json) · [Previous request](../20261224-west-banks-north/par-request.json)

`threads` is a top-level key of the klt request. Klt 0.10.8 passes it to every
OpenROAD stage as `-threads`, and each stage log reports what OpenROAD made of
it (`ORD-0030`). **A rerun must set `threads` to 2 as well.** The previous
record ran on one thread and this one is the first with two, so the two are
not matched on that variable.

## The check before the run

The ruling asked for the pin-against-track check to pass for all 500 pins
before the run was spent. It does, under OpenROAD's own rule: **0 of 500
off-grid.** Getting there needed one correction to the previous record's
model, and the run's own route log then agreed: no `DRT-0418` warning at all.

The previous record's `pin-grid.py` works in floating point. Run on this
request, with the origins read straight from the file, it reports 40 of bank
1's 125 pins off-grid at (11.06, 786.68), although its own search had named
that origin clean. At these origins a track lies exactly on the edge of many
pins, and the float sum `786.6 + 0.08` is not the float `786.68`. The model
cannot decide those pins.

`pin-grid-exact.py` is the same check taken from the OpenROAD source at
`6cb3f2b704`, in integer DBU as OpenROAD does it. The rule it implements:

- `getTrackLocs` (`drt/src/io/io_parser_helper.cpp`) counts a track when
  `start + k × spacing` lies in `[low, high]`, both ends inclusive. A track
  on a pin edge is a track through the pin.
- `checkFig` (same file) collects the layer's tracks in the pin's y-span and
  in its x-span. With `USENONPREFTRACKS` (`drt/src/drt-global.h`, default
  true) on a layer outside the router's unidirectional list, either set makes
  the pin on-grid.
- The grids are what `make_tracks` derives from the tech LEF's `PITCH` and
  `OFFSET`: met3 0.68 / 0.34 µm, met4 0.92 / 0.46 µm, in both directions.

Both choices were settled against the previous run's log, not assumed. At the
previous origins the either-direction rule reproduces the log's 202 `DRT-0418`
names for all four banks, and the layer-direction-only rule gives 282 and a
different list. Four pins there are on-grid only through a track on an edge
(bank 1 `din0[14]`, bank 2 `din0[5]` and `din0[28]`, bank 3 `din0[12]`), and
none of the four is in that list, so the router does count an edge.
[Previous log](../20261224-west-banks-north/openroad-a23793d2b4264ab4ad90fe58d430d97b-stdout.log.gz)

| Bank | Origin (µm) | Off-grid, float model | Off-grid, exact port | `DRT-0418` in this run's log |
|---|---|---:|---:|---:|
| 0 | (11.06, 52.80) | 0 | 0 | 0 |
| 1 | (11.06, 786.68) | 40 | 0 | 0 |
| 2 | (759.90, 712.18) | 0 | 0 | 0 |
| 3 | (1560.10, 712.18) | 0 | 0 | 0 |
| All | | 40 | **0 of 500** | **0** |

[Model](pin-grid-exact.py) · [Output](pin-grid-exact.txt) · [Route log](openroad-8caa590c1b4442cb9e3136404610daf1-stdout.log.gz).
The output is the model run on this record's request and checked against this
record's route log. To regenerate, with `TECH` the pinned open_pdks
`libs.ref/sky130_fd_sc_hd/techlef/sky130_fd_sc_hd__nom.tlef`:

    python3 layout/records/20261224-track-aligned-origins/pin-grid-exact.py \
      layout/records/20261224-track-aligned-origins/par-request.json \
      rtl/pdk/sky130/macro/sky130_sram_4kbyte_1rw1r_32x1024_8/sky130_sram_4kbyte_1rw1r_32x1024_8.lef \
      "$TECH" --window 0.2 \
      --log layout/records/20261224-track-aligned-origins/openroad-8caa590c1b4442cb9e3136404610daf1-stdout.log.gz

### On-grid includes a track on the edge

"Inclusive" does real work at these origins. These pins are on-grid with no
crossing track strictly inside them:

| Bank | On-grid only through a track on a pin edge | Through |
|---|---:|---|
| 0 | 0 | |
| 1 | 42 | a vertical met4 track on a pin's x-edge: 19 `din0`, 18 `dout0`, 2 `addr0`, 1 `addr1`, 2 `wmask0` |
| 2 | 5 | a vertical met3 track on a pin's x-edge: 3 `addr0`, `clk0`, `csb0` |
| 3 | 0 | |

Met4 is a vertical layer and met3 a horizontal one in this tech LEF, so the
bank 2 pins count through a track in the layer's non-preferred direction. In
all, 273 of the 500 pins have no track in their layer's preferred direction
here, and the previous log shows the router does not require one.

For each bank, the nearest origin at which every pin has a track strictly
inside is one manufacturing-grid step away, 5 nm, with a worst margin of 5 nm:
bank 1 up 5 nm, bank 2 west 5 nm. Banks 0 and 3 are already strict at their
origins, with a worst margin of 10 nm. I kept the origins the ruling names.
The margin is recorded because it bounds what this run can show: if the macro
terminals still route badly, an alignment that puts tracks further inside
every pin has not been tried.

## Measured geometry

The floorplan log places the macros at exactly the requested origins; nothing
snaps them.
[Floorplan log](openroad-092ccc7a560143eb88a1e2f2fca00df0-stdout.log.gz)

| Measure | Previous run | This run |
|---|---:|---:|
| Bank 0 | (11, 52.8) to (710.89, 730.365) | (11.06, 52.8) to (710.95, 730.365) |
| Bank 1 | (11, 786.6) to (710.89, 1464.165) | (11.06, 786.68) to (710.95, 1464.245) |
| Bank 2 | (760, 712) to (1459.89, 1389.565) | (759.9, 712.18) to (1459.79, 1389.745) |
| Bank 3 | (1560, 712) to (2259.89, 1389.565) | (1560.1, 712.18) to (2259.99, 1389.745) |
| Channel between banks 0 and 1 | 56.235 µm | 56.315 µm, +0.08 |
| Whole GCell rows in that channel | 8 (rows 106 to 113) | **8** (rows 106 to 113) |
| Bank 0 south edge to die edge | 52.800 µm | 52.800 µm |
| Bank 1 north edge to requested core edge | 17.435 µm | 17.355 µm |
| Channel east of the west banks | 49.11 µm | 48.95 µm, −0.16 |
| Gap between banks 2 and 3 | 100.11 µm | 100.31 µm, +0.20 |
| Core sites, after rows are cut around the macros | 1,717,932 | 1,718,434 |

The router's GCell grid starts at (0, 0) with 6.9 µm squares, as before
(`GRT-0023`, `DRT-0177`). OpenROAD still snaps the core to (10.12, 10.88)
with a north edge of 1479.68 µm (`IFP-0028`, `IFP-0101`).

The moved macros change the outline the placer sees, so pin and cell
placement were solved again: after CTS the design has 98,820 instances and
69,628 nets, against 98,769 and 69,590 before. That is a second difference
between this run and the previous one, next to the thread count.

## Global routing

**Closed.** Global routing ended with no overflow on any layer and wrote no
congestion report, because there was no overflow to report. Detailed routing
started at about 09:34 UTC.

| FastRoute final overflow | li1 | met1 | met2 | met3 | met4 | met5 | Total |
|---|---:|---:|---:|---:|---:|---:|---:|
| Previous run | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| This run | 0 | 0 | 0 | 0 | 0 | 0 | **0** |

| Layer | Resource | Demand | Usage |
|---|---:|---:|---:|
| met1 | 769,803 | 232,104 | 30.15 % |
| met2 | 612,532 | 137,968 | 22.52 % |
| met3 | 455,886 | 35,605 | 7.81 % |
| met4 | 301,780 | 8,291 | 2.75 % |
| met5 | 67,512 | 2,393 | 3.54 % |
| Total | 2,207,513 | 416,361 | 18.86 % |

Both tables are the route log's final `GRT-0096` report; the previous run's
total was 18.72 %. Global routing routed 69,442 nets, 3,922,436 µm of wire
and 465,672 vias, in 43 s after 17 extra congestion iterations. Both runs used
klt 0.10.8, OpenROAD `26Q3-1510-g6cb3f2b704`, open_pdks `f6eeac7d` and the
same netlist and macro views. [Route log](openroad-8caa590c1b4442cb9e3136404610daf1-stdout.log.gz) ·
[Previous record](../20261224-west-banks-north/NOTES.md)

## Detailed routing

Detailed routing read 98,820 components and 69,626 nets, generated pin access
for 259 unique instances, assigned tracks, and started its first (`0th`)
optimization iteration at about 09:34 UTC. **It reported no macro terminal off
the routing grid**, where the previous run reported 202.

Pin access completed with `#macroGenAp = 1024`, `#macroValidPlanarAp = 854`,
`#macroValidViaAp = 0` and `#macroNoAp = 0`. The previous run had 1,043
generated and 877 valid planar, with no macro pin without an access point
either. On-grid pins got fewer access points, not more; I did not investigate
why.

### Iteration 0

| Progress | Violations | This run, two threads | Previous run, one thread |
|---|---:|---:|---:|
| 10 % | 0 | 1 min 06 s | 3 min 03 s |
| 20 % | 0 | 5 min 59 s | 15 min 13 s |
| 30 % | 26,769 | 6 min 52 s | 17 min 35 s |
| 40 % | 26,769 | 11 min 58 s | 27 min 17 s |
| 50 % | 26,769 | 15 min 13 s | 33 min 32 s |
| 60 % | 53,203 | 17 min 36 s | 37 min 51 s |
| 70 % | 53,203 | 25 min 27 s | 50 min 57 s |
| 80 % | 78,631 | 26 min 30 s | stopped |
| 90 % | 78,631 | 34 min 41 s | |
| 100 % | 103,863 | 38 min 37 s | |
| After checking | **108,986** | 38 min 40 s | |

The previous run's violation counts on the rows it reached were 24,965 and
48,694. It never finished this iteration: 53 minutes brought it to 70 %.

### Iteration 1

| Progress | Violations | Elapsed |
|---|---:|---:|
| 10 % | 108,986 | 2 min 22 s |
| 20 % | 108,986 | 9 min 32 s |
| 30 % | 102,593 | 10 min 19 s |
| 40 % | 102,593 | 14 min 50 s |
| 50 % | 102,593 | 17 min 19 s |
| 60 % | 96,116 | 19 min 01 s |
| 70 % | 96,116 | 25 min 10 s |
| 80 % | 88,597 | 26 min 02 s |
| 90 % | 88,597 | 31 min 04 s |
| 100 % | 80,332 | 34 min 15 s |
| After checking | **80,336** | 34 min 19 s |

The second iteration removed 26 % of the violations the first left.

### Iteration 2, cut off

| Progress | Violations | Elapsed |
|---|---:|---:|
| 10 % | 80,336 | 2 min 03 s |
| 20 % | 80,336 | 8 min 38 s |
| 30 % | 78,601 | 9 min 31 s |

I stopped it there by ending the stage's `docker run` process with
`SIGKILL`. Klt reported the stage as `exited with code -9`, and the runner
recorded the envelope and the stage logs up to that 30 % line. OpenROAD
itself outlived that process by about a minute, in its container, before I
ended it too, with `SIGKILL`; the previous record found that it keeps routing
through `SIGTERM`. Nothing OpenROAD did in that minute is in the record. The
furthest stage reached is `cts`, because the route stage did not complete. [Error envelope](par.err)

Nothing of the partial detailed routing is saved: klt checkpoints between
stages, not inside one. A `klt place-and-route --resume` from this build
directory would reuse floorplan, placement and CTS and start detailed routing
again from the beginning.

A clean first pass would not have ended the stage either. Klt's route script
runs `repair_antennas` and a second `detailed_route` after the first, then the
antenna check, a routing-completeness count, timing, and only then the DEF,
netlist and stream.

## Time

The previous run gave OpenROAD one thread. This one gives it two, and every
stage log says so (`ORD-0030`). Both threads were busy throughout detailed
routing: iteration 0 used 1 h 15 min 58 s of processor time in 38 min 40 s.

| Time from launch | Previous run, one thread | This run, two threads |
|---|---:|---:|
| Route stage starts | not recorded | 10 min 43 s |
| Global routing done | about 14 min | 11 min 26 s |
| Iteration 0 starts | about 24 min | about 16 min 40 s |
| Iteration 0 ends | not reached | about 55 min |
| Iteration 1 ends | | about 90 min |

Per stage, where the logs time them: global routing 1 min 10 s, then 43 s;
pin access 9 min 28 s, then 4 min 12 s; track assignment 40 s, then 19 s.

The host is shared and both runs were slowed by it. Its one-minute load
average was 25 to 60 during the previous run; in the samples I took every few
minutes during this one it was between 10 and 155, on 16 cores.

## Macro power pins

Each macro's `vccd1` and `vssd1` pins are still unconnected (`PDN-0189`, 8
warnings), as in every earlier record. The `sky130hd` preset connects
`^VDD$`, `^VDDPE$`, `^VDDCE$`, `VPWR`, `VPB`, `^VSS$`, `^VSSE$`, `VGND`
and `VNB`, none of which is a macro supply pin name, and klt 0.10.8's
`request.power` has no field for more patterns (read in the package source;
not exercised). The ruling keeps this outside the run. A routed block with
floating SRAM supply pins is not power-complete, so this has to be settled
before item 2 is signed off. This floorplan has the same five `PDN-0110`
warnings as the previous one, met4-to-met5 vias that could not be inserted
just below bank 1's south edge.

## Die, SRAM fraction and placement

The die is 2800 × 1491.6 µm, 4.176 mm². The four macros occupy 1.897 mm²,
which is 45.4 % of the die and 46.5 % of the 4.083 mm² core. Macros are
placed from the LEF abstract. The full GDS is staged for the stream merge,
which this run did not reach.

After clock-tree synthesis the design has 98,820 instances, of which 98,816
are standard cells filling 27.6 % of the core, 69,628 nets and 94 terminals.
Clock-tree synthesis covers 4,849 register sinks and 8 macro sinks, as before.
[Floorplan metrics](npu_top_floorplan_metrics.json) · [CTS metrics](npu_top_cts_metrics.json)

## An earlier launch of the same request

The builder step before this one launched the same request at 08:40 UTC, from
this worktree, with the same invocation. That step ended abruptly at 08:57
UTC: the Loom daemon's log records it as having died while no daemon ran, and
the launch was killed with it, 17 minutes in. Floorplan, placement and clock
tree synthesis had finished and global routing had not started. It wrote no
record.

I count the authorized run as this one, the second launch, because the first
never reached routing and left nothing under `layout/records/`. The request
and inputs it staged are byte-identical to this record's
(`aborted-launch/inputs.sha256`). Its floorplan and placement logs match
this run's line for line, runtime lines aside, so those two stages were made
twice with the same result. Its console log and three stage logs are in
`aborted-launch/`; its clock-tree-synthesis log is the only stage this run
has no comparison for.

## What this does not establish

- That the block closes detailed routing. Two iterations ran, the violations
  fell from 108,986 to 80,336, and the third was cut off.
- How many iterations detailed routing needs on this block, or whether it
  converges at all.
- That the 202 formerly off-grid terminals route better for being on-grid.
  Pin access reported no macro pin without an access point before or after,
  and the violations were not attributed to any pin.
- That two threads change only the time. The two runs differ in thread count
  and in placement, and a detailed-route result can depend on the iteration
  order, which the thread count changes.
- Reproducibility beyond floorplan and placement, which the earlier launch
  repeated with the same logs. Clock-tree synthesis, global routing, detailed
  routing and the stream each ran once.

## Inputs and tools

Klt ran locally from the published `klayout-tools==0.10.8` package. The
runner checked OpenROAD's reported version against `flow/toolchain.json`
before staging inputs. On this host OpenROAD runs from the image
`openroad/orfs@sha256:bb7f31697fb8466ab61852fc796376cc16d9df38f762ccb733218b8a5e55824b`,
the same digest as the previous record. The netlist hash
matches the previous record's, and both SRAM views match `reuse.lock.json`.
[Tool versions](tool-versions.txt) · [Staged input hashes](inputs.sha256)

The runner writes everything here except `NOTES.md`, `pin-grid-exact.py` and
its output, the floorplan, place and CTS metrics, and `aborted-launch/`,
which I added.
