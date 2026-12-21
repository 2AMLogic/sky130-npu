# Wider-channel routing retry with klt 0.10.8

**Global routing failed.** FastRoute reproduced the baseline's 3,229 units of
overflow. Klt tried a CUGR detour from the same clock-tree synthesis (CTS)
checkpoint and rejected it for positive fractional overflow. The layout
runner exited 1 before detailed routing. No routed GDS, DEF or netlist was
produced, and T1 item 2 remains unmet. [Error envelope](par.err) · [Signoff report](../../../manifests/sky130-npu.signoff.json)

## Matched inputs

The single invocation was `./layout/run.sh --record 20261221-klt0108-blocked-gcell`
on 2026-12-21 under operator ruling `r44-q03`. The request is byte-identical
to the frozen wider-channel baseline. It uses the 8 × 8 netlist, a 20 ns
clock, seed 1 and four R0 SRAMs with no halo or keep-out. Each LEF footprint
is 699.890 × 677.565 µm. Together they occupy 1.897 mm² (48.05%) of the
2800 × 1410 µm die. The floorplan log records all four placements and warns
that each macro's `vccd1` and `vssd1` pins are unconnected (`PDN-0189`).
[Request](par-request.json) · [Floorplan log](openroad-321b5972979d40ffa331a16bee9a4f06-stdout.log.gz)

Klt ran locally from the published `klayout-tools==0.10.8` package (tag
commit `205088af99a38965ab88a173db25aa76df4f1d8d`). OpenROAD reported
`26Q3-1510-g6cb3f2b704`. Its executable and runtime libraries came from
the pinned `openroad/orfs` linux/amd64 manifest
`sha256:bda67bf258143f83893811d0aec0a4a304767d0b033027c90ac350e645a32337`.
The PDK was sky130A at open_pdks `f6eeac7dad085ffcc829ccfd721f7b4ce39edcf7`.
The netlist matches the archived hash. Both SRAM views match `reuse.lock.json`.
[Tool versions](tool-versions.txt) · [Staged input hashes](inputs.sha256) · [Baseline inputs](../20261120-klt092-baseline/tool-versions.txt)

## Primary route

The integer overflow in the final OpenROAD `GRT-0096` table matches
`error.congestion.global_route.overflow_per_layer` in `par.err`.
The raw congestion report matches the baseline byte for byte
(SHA-256 `21f1caac43f4d243f18ed4162717821b9a6624740b915d7366a78f5ca9f2b967`).
[FastRoute log](openroad-a1affb9c43204f7986900384e8f382a9-stdout.log.gz) · [Congestion report](npu_top_route_congestion.rpt) · [Frozen baseline](../20261120-klt092-baseline/NOTES.md)

| FastRoute | li1 | met1 | met2 | met3 | met4 | met5 | Total |
|---|---:|---:|---:|---:|---:|---:|---:|
| Baseline, klt 0.9.2 | 0 | 1,617 | 1,451 | 102 | 59 | 0 | 3,229 |
| Retry, klt 0.10.8 | 0 | 1,617 | 1,451 | 102 | 59 | 0 | 3,229 |

FastRoute stopped at `GRT-0116`. Klt's `route_blocked_gcell_overflow`
diagnostic attributes 3,169 units of overflow to 3,161 zero-capacity
directional edges involving 56 nets. It lists the 20 highest-ranked nets.
The largest contributor, bank 0's `dout1[13]`, appears on 137 blocked edges
with 137 units of overflow. Its in-footprint edges are in bank 1.
The failure envelope is on stderr (`par.err`), and `par.json` is empty.
[Named nets and regions](par.err) · [Primary route metrics](npu_top_route_metrics.json)

## Checked detour

`KLT_RETRY_BLOCKED_GCELL` triggered the automatic CUGR pass within this
invocation. CUGR's `GRT-0130` table reports **1,538.08 wire overflow** and
**83.98 via overflow**, with maximum edge overflow **3.17**. These are
fractional CUGR measurements. The matched comparison above uses FastRoute's
integer congestion in both runs. Klt emitted `KLT_REJECTED_GCELL_DETOUR`
and retained the primary failure. [Detour log](openroad-4407a3cef2964f469f669b7faf93b712-stdout.log.gz) · [Detour metrics](pnr_npu_top_route_detour.metrics.json)

The runner archived the request, primary metrics, raw report, envelope and
five stage logs. The input checksum list and detour metrics were collected
from the same build directory after exit using the recording steps now in
`layout/run.sh`. The version listing trims OpenROAD's trailing space and
prints klt's version prefix once. To verify the staged files from that build directory, run
`sha256sum -c ../records/20261221-klt0108-blocked-gcell/inputs.sha256`.
