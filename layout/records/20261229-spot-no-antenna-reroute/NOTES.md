# Route without the antenna repair re-route, on Spot

**Status: staged, NOT launched. No routing has run.** Every launch between
07:54 and 09:49 UTC on 2026-12-29 was refused for Spot capacity (exit 75).
The next step launches this job; it does not submit a new one.

This is attempt 2 under the operator ruling of 2026-12-28 on #43.

## What the last run showed to be wrong

In [`20261228-spot-macro-supply`](../20261228-spot-macro-supply/NOTES.md) the
first `detailed_route` call ended at 0 violations. klt then ran
`repair_antennas` (654 nets, 3,397 diodes) and a second `detailed_route`,
which was still at 52,816 violations when the eight-hour cap ended the job. So
no routed database was written.

## What changed in the request

| Field | Previous run | This run |
|---|---|---|
| `max_antenna_repair_iterations` | absent (klt's default, 1) | `0` |

With 0, klt calls neither `repair_antennas` nor the second `detailed_route`.
Antenna violations are still checked and reported, **not repaired**: a routed
result of this run is expected to carry them.

Nothing else in the request changed. `threads` 32, klt 0.10.14, OpenROAD
`26Q4-1310-g98c6045c72`, the same image and `heavylong` profile.

**Confound:** the netlist changed. #272 landed between the two runs, and this
run routes `rtl/synth/records/20261228-sky130-hd/` (sha256
`63d5d2248fcebfbfc7cc71d913e9e11b2bab064a9133de29d761c7f528fd5a73`), not
`0eef5aff…`. The job cap was set to 14,400 s (`--timeout`).

## Where it runs

Submitted with `layout/batch.sh submit` from commit `2bc858a6`
([batch-submit.json](batch-submit.json)). The shard is uploaded. The submit and
17 `layout/batch.sh launch` retries each waited for capacity and were refused
([batch-submit.log](batch-submit.log), `launches` in the JSON). An earlier
submit was killed by the caller's shell timeout during its capacity wait; it
launched nothing and left no receipt.

```sh
./layout/batch.sh launch  --record 20261229-spot-no-antenna-reroute
./layout/batch.sh collect --record 20261229-spot-no-antenna-reroute --wait 600
```

`batch.sh launch` runs the source archived at `2bc858a6`, so later commits do
not change what the job does.

## Result

None yet.
