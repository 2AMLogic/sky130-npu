# Route without the antenna repair re-route, current netlist, on Spot

**Status: collected 2026-12-29. Not routed: global routing ended with total
overflow 149 (`GRT-0116`), so detailed routing never ran.**

This is attempt 2 under the operator ruling of 2026-12-28 on #43. It uses
the December 29 synthesis record.

## What the last run showed to be wrong

In [`20261228-spot-macro-supply`](../20261228-spot-macro-supply/NOTES.md) the
first `detailed_route` call ended at 0 violations. klt then ran
`repair_antennas` (654 nets, 3,397 diodes) and a second `detailed_route`,
which was still at 52,816 violations when the eight-hour cap ended the job. So
no routed database was written.

## What changed since that run

| Input | Attempt 1 | This run |
|---|---|---|
| `max_antenna_repair_iterations` | absent (klt's default, 1) | `0` |
| netlist | `0eef5aff…` | `rtl/synth/records/20261229-sky130-hd/npu_top_synth.v` |
| job cap | 28,800 s | 14,400 s |

Netlist SHA-256:
`51c59380425fe0f6614139636433fcaaf87c7f9974b03ce7eebad72c8e9fd856`.

With 0, klt calls neither `repair_antennas` nor the second `detailed_route`.
Antenna violations are still checked and reported, **not repaired**: a routed
result of this run is expected to carry them.

Unchanged: the rest of `layout/par-request.json`, `threads` 32, klt 0.10.14,
OpenROAD `26Q4-1310-g98c6045c72`, the `heavylong` profile.

The netlist change is a confound in any comparison with attempt 1. It is here
because `main` moved on: the job staged for this lever in
[`20261229-spot-no-antenna-reroute`](../20261229-spot-no-antenna-reroute/NOTES.md)
held the December 28 netlist, never launched, and could not have produced the
deliverable.

## Where it runs

Submitted with `layout/batch.sh submit` from commit `a383649e`
([batch-submit.json](batch-submit.json), job
`rs-20261229T131119Z-a383649e-s00`). The submit's capacity wait and five
`layout/batch.sh launch` calls were refused for Spot capacity
([batch-submit.log](batch-submit.log), `launches` in the JSON). The sixth
launched the job at 14:19 UTC on 2026-12-29.

## Result

Collected with `layout/batch.sh collect --allow-partial`. The job
([batch-status.json](batch-status.json)) ran 580 s and `layout/run.sh` exited 1.
[par.err](par.err) is the klt error envelope (`route_blocked_gcell_overflow`);
`par.json` is empty. No GDS, DEF or netlist was written.

| FastRoute final overflow | met1 | met2 | met3 | met4 | met5 | Total |
|---|---:|---:|---:|---:|---:|---:|
| Attempt 1 | 0 | 0 | 0 | 0 | 0 | 0 |
| This run | 19 | 48 | 35 | 47 | 0 | **149** |

Resource use is 26.24 % (25.57 % in attempt 1), so the die as a whole is not
short of routing.

**Where it is.** Every entry of the
[congestion report](npu_top_route_congestion.rpt) lies by one corner, where
bank 0's north-east corner (x 710.95, y 730.365) passes bank 2's south-west
corner (x 759.90, y 712.18):

- 14 entries on edges with capacity (summed overflow 25) lie within x 676.2 to
  759.0, y 703.8 to 731.4: the throat of the 49 µm channel between those banks.
- 65 entries on zero-capacity edges inside the footprints of banks 0 and 2
  (summed overflow 70) lie within x 669.3 to 821.1, y 683.1 to 772.8: wires
  cutting across the two corners. They belong to 13 nets.

**Open nets:** not reported. **Design-rule errors:** not measured, since
detailed routing did not run.

The [floorplan log](openroad-204ed9dec43843e0990d4650bc552c9d-stdout.log.gz)
reports 41 `PDN-0110` warnings for met4-to-met5 vias on VSS, the same count
as in attempt 1. No stage reported `PDN-0189`. Routed connectivity of the
four macros' supply pins remains unverified.

## Compared with attempt 1

**No improvement.** Global routing went from closed to not closed, and no
design-rule count exists to compare. The netlist differs between the runs, so
placement differs, and this is not evidence that the antenna setting matters:
that setting acts after detailed routing, which was not reached.

For the ruling's stop condition, this is **one** attempt without improvement
(attempt 1 improved on the run before it).

## Not established

Whether this netlist routes at any origins, and whether skipping the re-route
yields a routed database. The next run changes the channel this one choked in.
