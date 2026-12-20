# 20261219-klt092-keepout-5 -- matched macro keep-out run: overflow worsens, 3,229 to 3,366

OpenROAD finished clock-tree synthesis and stopped in global routing with
`GRT-0116`. The final total overflow was **3,366**; the baseline's is **3,229**.
The keep-out **worsened** overflow by 137 (+4.2 %). The layout runner exited 1
and produced no routed GDS. [Route error](par.err) · [Route log](openroad-8eaf0ee841b2454195da3007880fea86-stdout.log.gz)

This is the before/after measurement that 2AMLogic/klayout-tools#5313 left
open (operator ruling of 2026-12-02, tracked on #43). That issue's hypothesis
was that a placement keep-out around a macro keeps standard cells, and with
them routing demand, off the macro edges and so lowers global-route overflow.
On this design the measurement refutes it.

## The one change against the baseline

`"keepout": 5` on each of the four `macros[]` entries, and nothing else. The
[request](par-request.json) here is `layout/par-request.json` at `afca91a`
(blob `acee86d8`, which is also the baseline record's request, byte for byte)
with that field added:

    sed 's/"orientation": "R0" }/"orientation": "R0", "keepout": 5 }/' layout/par-request.json

The diff is the four macro lines. `jq 'del(.macros[].keepout)'` of the result
equals the baseline request. Die, core, macro positions and orientations,
seed, density and clock period are unchanged. The committed
`layout/par-request.json` stays the baseline.

Everything else is the baseline's: klt 0.9.2, OpenROAD 26Q3-1510-g6cb3f2b704,
open_pdks `f6eeac7`, netlist `20261115-sky130-hd` (SHA-256 `0eef5aff70680d5da761fdf0adf85eef81d7e7970ae14761209ad53e88a04fef`).
[Tool versions and netlist hash](tool-versions.txt) is identical to the
baseline record's.

`./layout/run.sh --record 20261219-klt092-keepout-5` produced this record on
2026-12-19 with the request above placed at `layout/par-request.json` for the
run (the runner reads that path). One local run, about 7 minutes. The runner
wrote the request, envelope, stage logs, route metrics and
`tool-versions.txt`. `npu_top_route_congestion.rpt` was copied from the run's
`layout/build/.klt/place-and-route/` right after the run, because the runner
did not record the report until this change; it is byte-identical to
OpenROAD's output (SHA-256 `5a968520a785432d127c77d5df0beb39d576a3c0150c67d5365dd564815c71bc`).
This file and `attribute-overflow.py` were written after the run.

## The keep-out was in effect

Of the four stage scripts klt generated, only the floorplan script differs
from the same-host baseline re-run's: 41 commands against 45. The four
additions are one blockage per macro, each the footprint grown by 5 um:

    create_blockage -region {6.0 7.0 715.89 694.565}
    create_blockage -region {6.0 700.0 715.89 1387.565}
    create_blockage -region {755.0 707.0 1464.8899999999999 1394.565}
    create_blockage -region {1555.0 707.0 2264.89 1394.565}

The place, CTS and route scripts are byte-identical. The runner does not
record stage scripts; both sets were read from `layout/build/` before the
next run replaced them. Placement changed as the blockages imply: global
placement reports 1,996,261 um^2 of fixed instances against 1,976,728, 2,174
dummy instances against 2,016, and 32.069 % utilization against 31.735 %
([place log](openroad-bde8f0b039ea48898c123d8a77d36861-stdout.log.gz)).

Between bank 0 and bank 1, a 15.4 um gap, 5.4 um remains placeable. Bank 0's
blockage runs off the west and south edges of the core and bank 1's off the
west.

## Per-layer overflow, before and after

Both columns are the total congestion of OpenROAD's final `GRT-0096` table.
[Keep-out route log](openroad-8eaf0ee841b2454195da3007880fea86-stdout.log.gz) · [Baseline route log](../20261120-klt092-baseline/openroad-8170efdb6f8f4747887221aced9cf36c-stdout.log.gz)

| Layer | Baseline | Keep-out 5 um | Change |
|---|---:|---:|---:|
| li1 | 0 | 0 | 0 |
| met1 | 1,617 | 1,620 | +3 |
| met2 | 1,451 | 1,656 | +205 |
| met3 | 102 | 62 | -40 |
| met4 | 59 | 28 | -31 |
| met5 | 0 | 0 | 0 |
| **Total** | **3,229** | **3,366** | **+137 (+4.2 %)** |

**Keep-out reduced, left unchanged or worsened overflow: worsened.** met2
gained 205; met1 gained 3; met3 and met4 lost 71 between them.

Usage is 20.02 % against 20.06 %, wirelength is 3,819,129 um against
3,817,873 (+0.03 %), and 69,631 nets are routed against 69,561. One route-stage
event is new: OpenROAD disabled the non-default-width rule on two clock nets to
relieve congestion (`GRT-0297`, then `GRT-0273` for `clknet_0_clk` and
`delaynet_4_clk`). The baseline log has no such lines.

The raw report does not sum to the table in this run. It holds 3,345 GCell
records, 3,327 with overflow 1 and 18 with overflow 2, which is 3,363: three
below the table's 3,366. In the baseline record the two agree. The
`GRT-0096` table supplies the per-layer and overall comparison. The raw
report supplies GCell locations, directions and source lists. The
three-unit difference remains unexplained.

## Where the overflow sits

[Raw GCell report](npu_top_route_congestion.rpt), attributed by
[attribute-overflow.py](attribute-overflow.py): klt 0.9.2's
`parse_congestion_report` over the four `MPL-0035` boxes, with the same 5 um
band for both reports. Entries are records / units of overflow.

| | Baseline | Keep-out 5 um |
|---|---:|---:|
| GCell centre inside a macro footprint | 3,159 / 3,168 | 3,264 / 3,282 |
| In the 5 um band around a macro | 56 / 56 | 67 / 67 |
| Elsewhere | 5 / 5 | 14 / 14 |
| Bank 0 footprint or band (west, lower) | 1,555 / 1,559 | 1,596 / 1,603 |
| Bank 1 footprint or band (west, upper) | 1,660 / 1,665 | 1,735 / 1,746 |
| Bank 2 or 3 footprint or band (north) | 0 | 0 |
| GCell with capacity 0 | 3,161 / 3,169 | 3,272 / 3,290 |
| GCell with capacity 0, centre inside a footprint | 3,138 / 3,146 | 3,249 / 3,267 |
| Record naming a `u_banks/g_bank*` net | 3,220 / 3,229 | 3,342 / 3,360 |
| Horizontal | 1,714 / 1,719 | 1,676 / 1,682 |
| Vertical | 1,506 / 1,510 | 1,669 / 1,681 |

- Every baseline record names a net from bank 0, bank 1, or both. Three
  keep-out records name only `clknet_1_0_0_clk`, with one unit each. No
  record in either run names a bank 2 or bank 3 net.
- About 98 % of raw overflow is in GCells with zero routing capacity and
  about 98 % is centred inside a macro footprint. About 97 % meets both
  conditions. The interface breakdown assigns each record's overflow to
  its first listed bank net, or to its first listed source if it names no
  bank net. By that convention, `dout1` goes from 1,339 to 1,204 units,
  `rw_wdata` from 808 to 996, `rw_addr` from 775 to 785, and `dout0` from
  186 to 320.
- The band the keep-out cleared of standard cells still carries overflow,
  56 to 67. The worst 20 GCells are all inside a footprint, here as in the
  baseline (bank 1: 11, bank 0: 9; none in the band).
- In the raw report, vertical overflow rose by 171 units (1,510 to 1,681)
  and horizontal overflow fell by 37 (1,719 to 1,682). Every raw record
  prints `on Layer -`. The separate `GRT-0096` layer tables show met2
  rising by 205 units and met4 falling by 31.

Each in-footprint GCell contributes its overflow once to the set of banks
named in its full source list.

| Banks named by the GCell's sources | Baseline units | Keep-out units |
|---|---:|---:|
| Bank 0 only | 2,898 | 3,009 |
| Bank 1 only | 244 | 246 |
| Banks 0 and 1 | 26 | 24 |
| No bank (clock only in these reports) | 0 | 3 |
| **All in-footprint units** | **3,168** | **3,282** |

Cells naming only bank 0 account for 91.5 % of baseline in-footprint
overflow and 91.7 % of keep-out in-footprint overflow. Within that group,
1,513 baseline units and 1,528 keep-out units sit inside the bank 1
footprint. Counting every in-footprint cell, 2,771 baseline units (87 %)
and 2,923 keep-out units (89 %) lie more than 20 um from the nearest
edge of the surrounding macro.

The macro LEF obstructs met1 to met4 over the footprint. It puts port 0's
data pins on the south edge, port 1's read data on the north edge, and the
address bits on three edges (`20261111-macro-pin-geometry`). That record
inferred from pin geometry alone that nets whose pins face the wrong edge have
to cross the macro or go round it. This run shows those nets using GCells
inside the footprints, where the LEF leaves no capacity. A placement keep-out
acts only outside the footprint, so it cannot relieve them. That is consistent
with the result; it is not a measurement of the mechanism.

Bank 0 is boxed in on three sides in this floorplan. Its south edge, which
carries port 0's data pins, sits 1.1 um above the core boundary. Its north
edge faces a 15.4 um channel that it shares with bank 1's south edge, which
carries bank 1's port 0 data pins. Its west edge is 0.9 um from the core
boundary. Banks 2 and 3 have their port 0 edges facing open logic, with
nothing stacked on them, and no record names their nets. No recorded attempt
has changed that. Of the twelve earlier request records, ten keep bank 0 at
y = 12 and bank 1 at y = 705; the sandwich attempt changed the whole
floorplan; and `20261111-klt091-halo-15`, which moved both banks by a few
microns, failed at the floorplan stage. Moving bank 0 off the die boundary and
widening the channel between banks 0 and 1 keeps the sketch's topology, A west
and B north; `spec/floorplan-sketch.md` is not to scale and leaves channel
width to the placement run. It is an untried floorplan change and it is not
tried here: the ruling on #43 allows one run.

## The comparator

The frozen baseline record, `20261120-klt092-baseline`, was not made in this
session. To check that this host reproduces it, the committed request was run
once more here after this run: `20261219-klt092-baseline-rerun`. Its congestion
report is byte-identical to the frozen baseline's (SHA-256 `21f1caac43f4d243f18ed4162717821b9a6624740b915d7366a78f5ca9f2b967`),
and its four stage logs differ only in `Runtime` lines. The 137-unit difference
is the keep-out's, not run-to-run variation.

## Reading

- A 5 um placement keep-out on each macro does not reduce global-route
  overflow on this floorplan. It adds 137 units, 4.2 %, and routing still
  fails with `GRT-0116`.
- This refutes the hypothesis klayout-tools#5313 was filed on, for this design
  at this keep-out. One width was measured. A wider keep-out was not run, and
  nothing here says how another width would behave.
- Per the ruling on #43 no further lever is tried. The numbers go to #43 and
  to klayout-tools#5313, and the issue returns to the operator.
- No routed GDS. T1 item 2 stays unmet.
