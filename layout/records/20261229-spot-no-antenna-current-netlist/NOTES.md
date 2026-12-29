# Route without the antenna repair re-route, current netlist, on Spot

This is attempt 2 under the operator ruling of 2026-12-28 on #43, and the first
one to launch.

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

Not collected yet. Do not resubmit; collect with:

```sh
./layout/batch.sh collect --record 20261229-spot-no-antenna-current-netlist --wait 600
```
