# Wider channel between banks 0 and 2, on Spot

**Last recorded fleet state: staged.** The submission and 18 later launch
calls between 14:41 and 20:13 UTC on 2026-12-29 were refused for Spot
capacity. Each launch call returned exit 75.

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

The archived netlist has SHA-256
`51c59380425fe0f6614139636433fcaaf87c7f9974b03ce7eebad72c8e9fd856`,
matching [attempt 2's inputs](../20261229-spot-no-antenna-current-netlist/inputs.sha256).
The request keeps `max_antenna_repair_iterations: 0` and 32 threads. The
job pins klt 0.10.14, OpenROAD `26Q4-1310-g98c6045c72`, the `heavylong`
profile and a 14,400 s cap.

The archived request uses the LEF abstract for placement and routing and
supplies the full SRAM GDS for stream merge. KLayout reads the macro GDS as
165 cells with top cell `sky130_sram_4kbyte_1rw1r_32x1024_8`. Its bounding
box matches the LEF size of 699.89 × 677.565 µm. The four footprints cover
1.896884 mm² of the requested 2800 × 1491.6 µm die (45.42%).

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

No routing output has been collected. When the builder resumed at 16:48 UTC
on December 29 it could resolve the fleet scripts and run the AWS CLI, but the
CLI reported that the `batch-runner-submit` profile was missing. The guard
stopped at the fleet inventory read, before the launch command.

A later builder session had the profile. Between 18:31 and 20:13 UTC it ran
`layout/batch.sh launch` 12 times, a few minutes apart. Each call passed the
three unlaunched checks (recorded refusal, no instance, no stored status) and
was then refused by one of two shared fleet limits, `BATCH_MAX_VCPU=1024` or
`BATCH_MAX_CONCURRENT_INSTANCES=64` ([batch-launch.log](batch-launch.log),
`launches` in the JSON). At the last receipt the job was still staged.

The 22:23 UTC Codex session verified the request digest from commit
`834ac25a` against the submission receipt and the netlist, LEF and uncompressed
macro GDS digests against attempt 2's input hashes. The fleet `status` command
exited 1 at the inventory read with `The config profile (batch-runner-submit)
could not be found`. This adds no launch receipt. Resume the same job ID
with the commands above on a Claude or OpenCode host runtime with that profile.
The [fleet runbook](https://github.com/2AMLogic/2am/blob/main/infra/aws/loom-worker/README.md#batch-submit-on-every-crew-worker-2am9353)
describes where the submit identity is available.

There are no open-net or design-rule measurements for this shard. The last
completed comparison remains attempt 2, one attempt without improvement.
