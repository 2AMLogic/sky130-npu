# Route without the antenna repair re-route, on Spot

**Superseded, never launched: do not launch it.** The same request runs on the
current netlist in
[`20261229-spot-no-antenna-current-netlist`](../20261229-spot-no-antenna-current-netlist/NOTES.md).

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

**Netlist change between attempts.** #272 landed between the two runs.
Attempt 1 used netlist `0eef5aff…`. The staged attempt 2 uses
`rtl/synth/records/20261228-sky130-hd/npu_top_synth.v` (SHA-256
`63d5d2248fcebfbfc7cc71d913e9e11b2bab064a9133de29d761c7f528fd5a73`).
The job cap was set to 14,400 s (`--timeout`).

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

`batch.sh launch` runs the source archived at `2bc858a6`. Attribute any
returned GDS to the December 28 netlist above. The target branch at
`32330708` selects the December 29 synthesis record (netlist SHA-256
`51c59380425fe0f6614139636433fcaaf87c7f9974b03ce7eebad72c8e9fd856`), which
includes the diagonal accumulator-clear change from #281. Routing that
design requires a separate run.

## Result

None. At about 13:15 UTC on 2026-12-29 the job had no stored `status.json` and
no instance in the fleet inventory. It was not launched because its archived
netlist (`63d5d224…`) is no longer the one `main` selects, so a routed result
could not have been the deliverable.
