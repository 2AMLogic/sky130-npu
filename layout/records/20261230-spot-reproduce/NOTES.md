# Reproducibility re-run of the first routed result

**Collected 2026-12-30: the re-run reproduced the routed result bit for bit.** This is not a new layout attempt. It re-runs
the unchanged commit `834ac25a` of
[`20261229-spot-wide-west-channel`](../20261229-spot-wide-west-channel/NOTES.md)
to check the #43 acceptance criterion that a re-run from a clean copy
reproduces the stream hash. The fleet job archives that commit, so nothing
from a local checkout reaches it.

Job `rs-20261230T023837Z-834ac25a-s00`
([batch-submit.json](batch-submit.json)). The submission's capacity wait was
exhausted ([batch-submit.log](batch-submit.log)); `launch` started it at
03:01 UTC on 2026-12-30 ([batch-launch.log](batch-launch.log)).

```sh
./layout/batch.sh collect --record 20261230-spot-reproduce --wait 600
```

Compare `routed gds sha256` in `tool-versions.txt` with
`4d183960896c454ee5830e80b5aeb6e8b7cb86ea2e72a20b9085625edb0fdebb`. If it
differs, compare the DEF and netlist and record what differs. Note the runner
image each run used (`batch-status.json` `ami_id`).

## Result

The job finished `done` with no retry on an `m6i.8xlarge`
([batch-run.json](batch-run.json), [batch-status.json](batch-status.json)).
Both runs used runner image `ami-0b9d55da80622d603`, klt 0.10.14, OpenROAD
`26Q4-1310-g98c6045c72`, 32 threads and the same input hashes
([inputs.sha256](inputs.sha256)).

| Uncompressed file | SHA-256, both runs |
|---|---|
| `npu_top.gds` | `4d183960896c454ee5830e80b5aeb6e8b7cb86ea2e72a20b9085625edb0fdebb` |
| `npu_top.def` | `01f4920de74d06cecfbc082277ce51c9db1a0687b0e43518c22a0b54c8a211f3` |
| `npu_top_routed.v` | `936ca749faf73f5ac4c175925be335a18550b7aa33239c0912146dca6f727295` |

The committed `npu_top.gds.gz` files are also identical
(`b931ee5d109c4a768d2f6586a9aecdca1fe7f8d326cb5e49d448387d33120ba9`). This
shows reproduction on one tool build, runner image and instance type. It does
not show that another image or thread count gives the same bytes. Open nets
and design-rule errors are unchanged from the run repeated, as expected; this
is not a layout attempt and does not count toward the two-in-a-row stop.

### Supply continuity

[supply-continuity.txt](supply-continuity.txt) is
`layout/supply-continuity.py` on this stream. Over met3 to met5 alone,
`vccd1` of all four macros is one net, `vssd1` is another, both reach metal
outside the macros, and the two are not joined on those layers. The same
script fails on a copy with the top-level via4 shapes removed (four separate
nets per supply). It is a continuity check, not LVS (#45).
