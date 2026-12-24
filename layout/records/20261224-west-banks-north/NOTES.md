# West banks moved north: global routing closes, detailed routing does not finish

**Global routing closed with zero overflow, for the first time on this
block. Detailed routing then ran for the first time and did not finish inside
this builder step.** Bank 0's south edge now has seven GCell rows to the die
edge instead of 1.74, and the 133 units of overflow that remained there are
gone. The run was stopped 53 minutes into detailed routing, at 70 % of its
first iteration. No routed GDS, DEF or netlist was produced, and T1 item 2
remains unmet. [Error envelope](par.err)

Two things learned in the detailed-route half matter for the next run:

- **202 of the 500 macro terminals have no pin on the routing-track grid**
  (OpenROAD `DRT-0418`). This is not a lack of access points: pin access ran
  afterwards, completed, and reported `#macroNoAp = 0`. Whether the off-grid
  terminals would route cleanly is untested. A model of pin against track
  reproduces OpenROAD's list for all 500 pins and finds, shifted at most
  0.18 µm on either axis from each current origin, an origin where all 125
  pins of a bank are on-grid. [Model](pin-grid.py) · [Output](pin-grid.txt)
- **One OpenROAD thread is slow on this block.** The first detailed-route
  iteration reached 70 % in 53 minutes on a loaded host.
  [Detailed-route log](openroad-a23793d2b4264ab4ad90fe58d430d97b-stdout.log.gz)

This is the one run authorized by the operator ruling of 2026-12-23 on #43
(round `20261223-r49`, `r49-q61`, option a). The single invocation was
`./layout/run.sh --record 20261224-west-banks-north`, with the request
committed at `811159a`. It ran from 02:21 to 03:38 UTC on 2026-12-24,
77 minutes in all.

## What changed in the request

| Field | Previous run | This run |
|---|---:|---:|
| Bank 0 `y_um` | 12 | 52.8 |
| Bank 1 `y_um` | 745.8 | 786.6 |
| `die_area_um` north edge | 1450.8 | 1491.6 |
| `core_area_um` north edge | 1440.8 | 1481.6 |

Nothing else differs from the eight-row-channel request: the 8 × 8 netlist,
the 20 ns clock, seed 1, four R0 macros, no halo and no keep-out. Banks 2
and 3 keep their coordinates.
[Request](par-request.json) · [Previous request](../20261222-west-channel-8row/par-request.json)

The ruling asked for at least five whole GCell rows between bank 0's south
edge and the die edge. Five rows are 34.5 µm at the router's 6.9 µm grid.
The move is 40.8 µm, the same increment the channel widening used, which
leaves seven whole rows. The two extra rows cost 0.038 mm², 0.9 % of the
die, and only one run was authorized.

The die had to grow. Bank 1's north edge sat 17.435 µm below the core's
north edge, less than the move. Bank 1, the die and the core all move north
by the same 40.8 µm, so that 17.435 µm gap and the channel between the west
banks are unchanged.

The taller die has side effects that cannot be separated from the move: the
core gains 15 standard-cell rows, the free strip north of banks 2 and 3
grows by 40.8 µm, and pin and cell placement are solved again on the new
outline.

## Measured geometry

The floorplan log places bank 0 at y = 52.800 to 730.365 µm and bank 1 at
y = 786.600 to 1464.165 µm.
[Floorplan log](openroad-6bf10ba7923e4c4893f69715bd525287-stdout.log.gz)

| Measure | Previous run | This run |
|---|---:|---:|
| Bank 0 south edge to die edge | 12.000 µm, 1.74 GCell heights | 52.800 µm, 7.65 GCell heights |
| Whole GCell rows wholly south of bank 0 | 1 (row 0, y = 0 to 6.9) | **7** (rows 0 to 6, y = 0 to 48.3) |
| Bank 0 south edge to core edge | 2.000 µm | 42.800 µm |
| Channel between banks 0 and 1 | 56.235 µm | 56.235 µm, 8.15 GCell heights |
| Whole GCell rows in that channel | 8 (rows 100 to 107) | **8** (rows 106 to 113) |
| Bank 1 north edge to core edge | 17.435 µm | 17.435 µm |

The two core-edge rows are measured against the requested `core_area_um`.
OpenROAD snaps the core to (10.12, 10.88) at the lower left (`IFP-0028`), and
its north edge is at 1438.88 µm in the previous run and 1479.68 µm in this one
(`IFP-0101`). Against the snapped core, bank 1's gap is 15.515 µm in both.

The router's GCell grid starts at (0, 0) (`GRT-0023` in the route log) with
6.9 µm squares (`DRT-0177`, `GCELLGRID Y 0 DO 216 STEP 6900`, in the same
log). The eight-row channel is kept, as the ruling required.

## Global routing

**Closed.** The flow completed floorplan, placement and clock-tree synthesis,
and global routing ended with no overflow on any layer. No GCell edge is
fully blocked, so klt's blocked-edge check passed and it did not run its
CUGR detour. Detailed routing started at 02:35 UTC.

| FastRoute final overflow | li1 | met1 | met2 | met3 | met4 | met5 | Total |
|---|---:|---:|---:|---:|---:|---:|---:|
| Previous run, bank 0 at the die edge | 0 | 88 | 45 | 0 | 0 | 0 | 133 |
| This run, bank 0 on a seven-row strip | 0 | 0 | 0 | 0 | 0 | 0 | **0** |

| Layer | Resource | Demand | Usage |
|---|---:|---:|---:|
| met1 | 769,754 | 225,064 | 29.24 % |
| met2 | 612,434 | 134,503 | 21.96 % |
| met3 | 455,837 | 42,885 | 9.41 % |
| met4 | 301,976 | 8,753 | 2.90 % |
| met5 | 67,512 | 2,141 | 3.17 % |
| Total | 2,207,513 | 413,346 | 18.72 % |

Both tables are the route log's final `GRT-0096` report. Global routing
routed 69,404 nets, 3,894,387 µm of wire and 464,601 vias, in 1 min 10 s
after 25 extra congestion iterations. It wrote no congestion report, because
there was no overflow to report. Both runs used klt 0.10.8, OpenROAD
`26Q3-1510-g6cb3f2b704`, open_pdks `f6eeac7d` and the same netlist and
macro views. [Route log](openroad-a23793d2b4264ab4ad90fe58d430d97b-stdout.log.gz) ·
[Previous record](../20261222-west-channel-8row/NOTES.md)

## Detailed routing

Detailed routing read 98,769 components and 69,588 nets, generated pin
access for 254 unique instance patterns, assigned tracks, and started its
first (`0th`) optimization iteration at about 02:45 UTC. Its progress lines
are:

| Iteration 0 progress | Violations | Elapsed |
|---|---:|---:|
| 10 % | 0 | 3 min 03 s |
| 20 % | 0 | 15 min 13 s |
| 30 % | 24,965 | 17 min 35 s |
| 40 % | 24,965 | 27 min 17 s |
| 50 % | 24,965 | 33 min 32 s |
| 60 % | 48,694 | 37 min 51 s |
| 70 % | 48,694 | 50 min 57 s |

I stopped it there, 53 minutes into the iteration, by ending the route
stage's OpenROAD process. OpenROAD did not exit on `SIGTERM` at 03:33 UTC
and kept routing; `SIGKILL` at 03:38:11 UTC ended it. Klt reported the
stage as `exited with code 137` and the runner recorded the envelope and
the stage logs, so the record is complete up to that point. The furthest
stage reached is `cts`, because the route stage did not complete.

Nothing of the partial detailed routing is saved: klt checkpoints between
stages, not inside one. A `klt place-and-route --resume` from this build
directory would reuse floorplan, placement and CTS and start detailed
routing again from the beginning.

### 202 macro terminals are off the routing grid

Every signal pin of the SRAM abstract is a 0.38 × 0.38 µm square: 108 on
met4 and 17 on met3. Before routing, OpenROAD checks each macro pin for a
track of the pin's own layer passing through it, in either track direction
(`checkFig` in `drt/src/io/io_parser_helper.cpp` at `6cb3f2b704`), and
prints `DRT-0418 Term ... has no pins on routing grid` for each miss. In
this design the tracks are 0.92 µm apart on met4 and 0.68 µm apart on met3
(route log, `GRT-0088`). A 0.38 µm square contains a track only where the
macro origin happens to put it.

The warning is about tracks, not access points. Pin access runs after it, and
in this run reported `#macroGenAp = 1043`, `#macroValidPlanarAp = 877`,
`#macroValidViaAp = 0` and `#macroNoAp = 0`, then completed (`DRT-0166`). At
the same commit, a connected signal terminal of a macro that gets no access
point is a fatal error, `DRT-0073` (`genInstAccessPoints` in
`drt/src/pa/FlexPA_acc_point.cpp`), and macro pins may take access points off
the track grid. So every such terminal got at least one access point,
including the 202.

| Bank | Origin (µm) | Off-grid terminals | On-grid terminals |
|---|---|---:|---:|
| 0 | (11, 52.8) | 2 | 123 |
| 1 | (11, 786.6) | 64 | 61 |
| 2 | (760, 712) | 66 | 59 |
| 3 | (1560, 712) | 70 | 55 |
| All | | **202** | 298 |

The off-grid names are in the route log under `DRT-0418`. Bank 0 is the
lucky one: at y = 52.8 a horizontal met4 track at y = 52.9 crosses all 73
of its south-edge pins and one at y = 730.02 crosses its north-edge pins.
Its two misses are met3 `addr1[4]` and `addr1[6]` on the east edge. Banks 1
to 3 rely on vertical tracks through individual pins, which is why about
half of theirs miss. Bank 0's luck is a side effect of the move, not a
design of it: 40.8 µm is not a whole number of 0.92 µm met4 pitches.

`pin-grid.py` applies that rule to the request's origins. Its list is
identical to the route log's for all four banks. It then finds, within
1.5 µm of each origin, the origins at which every pin is on-grid:

| Bank | Nearest all-on-grid origin (µm) | Shift in x, y (µm) |
|---|---|---:|
| 0 | (11.06, 52.80) | +0.06, 0 |
| 1 | (11.06, 786.68) | +0.06, +0.08 |
| 2 | (759.90, 712.18) | -0.10, +0.18 |
| 3 | (1560.10, 712.18) | +0.10, +0.18 |

Banks 0 and 1 have no shared shift within 1.5 µm that clears both, so the
channel between them would change by 0.08 µm. These are arithmetic on pin
and track positions, not a route: they say where the pins land, nothing
about congestion or whether detailed routing closes. To regenerate:

    python3 layout/records/20261224-west-banks-north/pin-grid.py \
      layout/records/20261224-west-banks-north/par-request.json \
      rtl/pdk/sky130/macro/sky130_sram_4kbyte_1rw1r_32x1024_8/sky130_sram_4kbyte_1rw1r_32x1024_8.lef

Added 2026-12-24 with the [track-aligned run](../20261224-track-aligned-origins/NOTES.md):
`pin-grid.py` works in floating point and cannot decide a pin whose edge
lies exactly on a track. Read the origins it recommends for bank 1 from a
file and it reports 40 of that bank's pins off-grid at (11.06, 786.68).
`pin-grid-exact.py` in that record is the same check in integer DBU, taken
from the OpenROAD source; on this record's request and route log it
reproduces the same 202 names.

### Time

The runner gives OpenROAD one thread (`ORD-0030`). In this build
`detailed_route` has no thread option of its own and uses that count, so
klt's `request.threads` is what would change it. The host was shared: its
load average was 25 to 60 on 16 cores while the run was going, so these
times are pessimistic.

## Macro power pins

Each macro's `vccd1` and `vssd1` pins are still unconnected (`PDN-0189`, 8
warnings), as in every earlier record. The `sky130hd` preset connects
`^VDD$`, `^VDDPE$`, `^VDDCE$`, `VPWR`, `VPB`, `^VSS$`, `^VSSE$`, `VGND`
and `VNB`, none of which is a macro supply pin name, and klt 0.10.8's
`request.power` has no field for more patterns (read in the package
source; not exercised). A routed block with floating SRAM supply pins is
not power-complete, so this has to be settled before item 2 is signed off.
This floorplan adds five `PDN-0110` warnings, met4-to-met5 vias that could
not be inserted just below bank 1's south edge; the previous run had eight.

## Die, SRAM fraction and placement

The die is 2800 × 1491.6 µm, 4.176 mm² (previous run 4.062 mm²). The four
macros occupy 1.897 mm², which is 45.4 % of the die and 46.5 % of the
4.083 mm² core. Macros are placed from the LEF abstract. The full GDS is
staged for the stream merge, which this run did not reach.

The floorplan has 99,692 instances, of which 99,688 are standard cells on
1,042 rows, 71,142 nets and 94 input/output pins. Standard cells fill
27.6 % of the core. Clock-tree synthesis covers 4,849 register sinks and
8 macro sinks.
[Floorplan metrics](npu_top_floorplan_metrics.json) · [CTS metrics](npu_top_cts_metrics.json)

## What this does not establish

- That the block closes detailed routing. Detailed routing did not finish,
  and no iteration after the first ran.
- That the 202 off-grid terminals cause opens or violations, or that moving
  the origins onto the tracks would help. They have access points, the first
  iteration never finished, and its violation counts were not attributed to
  any pin.
- That moving bank 0 off the die edge is what closed global routing, rather
  than the taller die or the new placement. They changed together, as the
  ruling intended.
- How long detailed routing takes on this block with pins on-grid and more
  than one thread.
- Reproducibility of this run. It ran once.

## Inputs and tools

Klt ran locally from the published `klayout-tools==0.10.8` package. The
runner checked OpenROAD's reported version against `flow/toolchain.json`
before staging inputs. On this host OpenROAD runs from the image
`openroad/orfs@sha256:bb7f31697fb8466ab61852fc796376cc16d9df38f762ccb733218b8a5e55824b`,
the same digest as the previous record. The netlist hash matches the
previous record's, and both SRAM views match `reuse.lock.json`.
[Tool versions](tool-versions.txt) · [Staged input hashes](inputs.sha256)

The runner writes everything here except four files: `NOTES.md`, `pin-grid.py`
and its output, and the floorplan, place and CTS metrics, which I copied
from the build directory.
