# West SRAM channel widened to eight GCell rows

**Global routing still fails, with 133 units of overflow instead of 3,229.**
Widening the channel between the two west banks removed every overflow
record in that channel, in bank 1 and on bank 1's nets. What is left is on
bank 0's south edge, which this run did not change. FastRoute stopped at
`GRT-0116`, klt's CUGR detour was rejected, and detailed routing never
started. No routed GDS, DEF or netlist was produced, and T1 item 2 remains
unmet. [Error envelope](par.err) · [Attribution](attribution.txt)

This is the one run authorized by the operator ruling of 2026-12-22 on #43
(round `20261222-r47`, `r47-v49`). The single invocation was
`./layout/run.sh --record 20261222-west-channel-8row`, with the request
committed at `1325e92`. It took 14 min 35 s on one OpenROAD thread.

## What changed in the request

| Field | Baseline | This run |
|---|---:|---:|
| Bank 1 `y_um` | 705 | 745.8 |
| `die_area_um` north edge | 1410 | 1450.8 |
| `core_area_um` north edge | 1400 | 1440.8 |

Nothing else differs from the frozen wider-channel baseline: the 8 × 8
netlist, the 20 ns clock, seed 1, four R0 macros, no halo and no keep-out.
Banks 0, 2 and 3 keep their coordinates.
[Request](par-request.json) · [Baseline request](../20261221-klt0108-blocked-gcell/par-request.json)

The die had to grow. Bank 1's north edge sat 17.435 µm below the core's
north edge, and five GCell rows need it at least 19.5 µm further north.
Bank 0 has under 2 µm to the core's south edge, so the gap could not open
southward. Bank 1, the die and the core all move north by the same 40.8 µm,
which keeps bank 1's distance to the core edge at 17.435 µm. The 40.8 µm is
15 standard-cell rows and a whole number of met1, met3 and met5 pitches, so
bank 1 keeps its alignment to the rows and the horizontal tracks.

The taller die has three side effects that cannot be separated from the
channel change. The core gains 15 rows (510 to 525). The free strip north
of banks 2 and 3 grows by 40.8 µm. Pin and cell placement are solved again
on the new outline. The baseline report names no net of bank 2 or bank 3,
so their strip was not a limit before.

The ruling set a floor of five rows. Eight were used because only one run
was authorized. The macro LEF puts 35 signal pins on a north edge and 73 on
a south edge, so 108 pins face this channel. Upstream measured 63 tracks in
the two-row channel and about 32 more per added row (klayout-tools PR
10167, which counts 110 pins). On those figures five rows offer about 159
tracks and eight about 255. These are upstream's measurements extrapolated;
this run did not measure track counts.

## Measured channel width

The floorplan log places bank 0's north edge at y = 689.565 µm and bank 1's
south edge at y = 745.800 µm. The gap is 56.235 µm, which is 8.15 GCell
heights at the router's 6.9 µm grid (origin 0, 0). GCell rows 100 to 107
(y = 690.0 to 745.2 µm) lie wholly between the two footprints: **eight
rows**. The baseline gap was 15.435 µm, 2.24 GCell heights, with two whole
rows. [Floorplan log](openroad-e0ee6d50b35040fd9ddf3cccb1759bb4-stdout.log.gz) · [Baseline attribution](attribution-baseline.txt)

## Global routing

The flow completed floorplan, placement and clock-tree synthesis. The route
stage failed in global routing, so the furthest stage reached is `cts`.
The failure envelope is on stderr (`par.err`) and `par.json` is empty.

| FastRoute overflow | li1 | met1 | met2 | met3 | met4 | met5 | Total |
|---|---:|---:|---:|---:|---:|---:|---:|
| Baseline, two-row channel | 0 | 1,617 | 1,451 | 102 | 59 | 0 | 3,229 |
| This run, eight-row channel | 0 | 88 | 45 | 0 | 0 | 0 | 133 |
| Change | 0 | -1,529 | -1,406 | -102 | -59 | 0 | -3,096 |

The per-layer figures are the final `GRT-0096` table and match
`error.congestion.global_route.overflow_per_layer` in `par.err`. The
largest overflow on any GCell edge in the raw report fell from 2 to 1.
Both runs used klt
0.10.8, OpenROAD `26Q3-1510-g6cb3f2b704`, open_pdks `f6eeac7d` and the same
netlist and macro views.
[FastRoute log](openroad-c10bacedac25486bb08b776e6c32e2b9-stdout.log.gz) · [Congestion report](npu_top_route_congestion.rpt) · [Baseline record](../20261221-klt0108-blocked-gcell/NOTES.md)

Klt's `route_blocked_gcell_overflow` diagnostic now counts 123
zero-capacity directional edges on four nets. The baseline had 3,161 edges
on 56 nets.

| Net | Macro pin | Blocked edges |
|---|---|---:|
| `g_bank[0].rw_wdata[12]` | bank 0 `din0[12]`, south edge | 48 |
| `clknet_1_0_0_clk` | clock tree branch | 39 |
| `g_bank[0].rw_wdata[21]` | bank 0 `din0[21]`, south edge | 26 |
| `g_bank[0].r_addr[7]` | bank 0 `addr1[7]`, south edge | 10 |

The CUGR detour from the same CTS checkpoint ended with 1,088.98 wire
overflow and 59.66 via overflow, maximum edge overflow 4.39. These are
fractional CUGR figures and are not comparable with FastRoute's integers.
The baseline's detour ended with 1,538.08 and 83.98. Klt emitted
`KLT_REJECTED_GCELL_DETOUR` and kept the primary failure. CUGR prints its
bottleneck as `(1, 80, 100)`. If those are layer, column and row indices
the bottleneck is in the first channel row above bank 0, but the log does
not label the fields.
[Detour log](openroad-598df2fbc48f4360bd28d46f9cdd20c9-stdout.log.gz) · [Detour metrics](pnr_npu_top_route_detour.metrics.json)

## Where the overflow went

`attribute-overflow.py` assigns each record's overflow to the region
holding the GCell centre and to the pin edge of the first bank net the
record names. It reads only the raw congestion report, the request and the
macro LEF.

| Overflow units, by pin edge of the net | Baseline | This run |
|---|---:|---:|
| Bank 0 north edge (faces the west channel) | 1,364 | 0 |
| Bank 1 south edge (faces the west channel) | 271 | 0 |
| Bank 0 west edge (11 µm from the die edge) | 600 | 0 |
| Bank 0 south edge (12 µm from the die edge) | 994 | 94 |
| Clock net, no bank net named | 0 | 39 |
| Total | 3,229 | 133 |

| Overflow units, by region | Baseline | This run |
|---|---:|---:|
| Inside bank 1's footprint | 1,643 | 0 |
| Inside bank 0's footprint | 1,525 | 119 |
| Strip south of bank 0 | 27 | 14 |
| West channel | 22 | 0 |
| Strip west of the west banks | 12 | 0 |

The nets on bank 0's west edge also cleared. In the baseline they crossed
bank 1's interior (351 of their 600 units), which they no longer do.

All 133 remaining units are at bank 0's south-east corner, between
x = 510.6 and 703.8 µm and below y = 151.8 µm. Bank 0's south edge carries
73 pins and sits 12 µm above the die edge, which is 1.74 GCell heights. At
the strip's east end the row at y = 0 to 6.9 µm has capacity 32 and usage
33, and the row at y = 6.9 to 13.8 µm has capacity 23 and usage 24. Those
ten records are the only overflow on edges with capacity. The four nets in
the table above cross bank 0's interior instead. Counting those four, the
strip's east end is asked to carry six nets more than its 55 tracks.

## What this does not establish

- That the block routes once bank 0's south edge has more room. Moving
  bank 0 off the die boundary was outside the ruling and was not run.
- Anything past global routing. The CUGR detour's fractional overflow is
  still above 1,000, and detailed routing has not run on this block.
- Reproducibility of this run. It ran once. The same-host control in
  `20261219-klt092-baseline-rerun` reproduced the baseline's report byte
  for byte, which is the only evidence about run-to-run variation.

## Die, SRAM fraction and power

The die is 2800 × 1450.8 µm, 4.062 mm² (baseline 3.948 mm²). The four
macros occupy 1.897 mm², which is 46.7 % of the die and 47.8 % of the
3.970 mm² core. Macros are placed from the LEF abstract. The full GDS is
staged for the stream merge, which this run did not reach.

Each macro's `vccd1` and `vssd1` pins are still unconnected (`PDN-0189`),
as in every earlier record. This floorplan adds eight `PDN-0110` warnings:
no met4-to-met5 via on VDD at y = 744.48 to 745.20 µm, just below bank 1's
new south edge. The baseline floorplan log has none.

## Inputs and tools

Klt ran locally from the published `klayout-tools==0.10.8` package. The
runner checked OpenROAD's reported version against `flow/toolchain.json`
before staging inputs. On this host OpenROAD runs from the image
`openroad/orfs@sha256:bb7f31697fb8466ab61852fc796376cc16d9df38f762ccb733218b8a5e55824b`.
The 2026-12-21 record names a different digest for the same version
string, and the two were not compared beyond that string. The netlist hash
matches the baseline's, and both SRAM views match `reuse.lock.json`.
[Tool versions](tool-versions.txt) · [Staged input hashes](inputs.sha256)

To regenerate the two attribution files from the repository root:

    LEF=rtl/pdk/sky130/macro/sky130_sram_4kbyte_1rw1r_32x1024_8/sky130_sram_4kbyte_1rw1r_32x1024_8.lef
    R=layout/records
    python3 $R/20261222-west-channel-8row/attribute-overflow.py \
      $R/20261222-west-channel-8row/npu_top_route_congestion.rpt \
      $R/20261222-west-channel-8row/par-request.json $LEF
    python3 $R/20261222-west-channel-8row/attribute-overflow.py \
      $R/20261221-klt0108-blocked-gcell/npu_top_route_congestion.rpt \
      $R/20261221-klt0108-blocked-gcell/par-request.json $LEF
