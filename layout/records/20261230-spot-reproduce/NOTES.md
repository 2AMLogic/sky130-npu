# Reproducibility re-run of the first routed result

**Launched, not yet collected.** This is not a new layout attempt. It re-runs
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

To be written.
