# Wider channel between banks 0 and 2, on Spot

**Status: staged, NOT launched. No routing has run.** Every launch between
14:41 and 15:46 UTC on 2026-12-29 was refused for Spot capacity (exit 75).
The next step launches this job; it does not submit a new one.

This is attempt 3 under the operator ruling of 2026-12-28 on #43.

## What the last run showed to be wrong

In
[`20261229-spot-no-antenna-current-netlist`](../20261229-spot-no-antenna-current-netlist/NOTES.md)
global routing ended with total overflow 149. Every entry of its congestion
report lies by the corner where bank 0's north-east corner passes bank 2's
south-west corner: the throat of the 48.95 µm channel between them, and wires
cutting across the two footprints next to it.

## What changed in the request

| Field | Previous run | This run |
|---|---:|---:|
| Bank 2 `x_um` | 759.90 | 806.82 |
| Bank 3 `x_um` | 1560.10 | 1607.02 |

Both banks move east by 46.92 µm, so the channel between banks 0 and 2 grows
from 48.95 to 95.87 µm and the gap between banks 2 and 3 is unchanged. The
shift is three times 15.64 µm, a whole number of met1 to met4 pitches, so the
pins keep their place against the tracks. The integer-DBU check of the
track-aligned record
(`20261224-track-aligned-origins/pin-grid-exact.py`) reports 0 of 500 macro
pins off-grid at these origins.

Nothing else changed: netlist `51c59380…`, `max_antenna_repair_iterations: 0`,
`threads` 32, klt 0.10.14, OpenROAD `26Q4-1310-g98c6045c72`, the `heavylong`
profile, a 14,400 s job cap.

## Where it runs

Submitted with `layout/batch.sh submit` from commit `834ac25a`
([batch-submit.json](batch-submit.json), job
`rs-20261229T144132Z-834ac25a-s00`). The shard is uploaded. Refusals are in
[batch-submit.log](batch-submit.log) and `launches` in the JSON.

```sh
./layout/batch.sh launch  --record 20261229-spot-wide-west-channel
./layout/batch.sh collect --record 20261229-spot-wide-west-channel --wait 600
```

## Result

None yet.
