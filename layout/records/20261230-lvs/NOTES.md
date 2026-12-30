# LVS of the routed stream (T1 item 4, #45)

`lvs.json.gz` is `status: match` with `power_connectivity.status: match`.
Treatment, warnings and limits: [`layout/README.md`](../../README.md#lvs).

## How it ran

`./layout/lvs.sh submit` from commit `521275d4`, as a `repo-script` Spot job
(`heavy` profile, `m6i.4xlarge`, 6,883 s for the compare and its control, one
after the other; klt 0.10.14, open_pdks `f6eeac7`). See `batch-run.json` and
`batch-console.txt`.

Differences from the runner as committed now:

- It ran the two compares one after the other, on the
  `heavy` profile (2 h cap, which this run nearly used). The runner now uses
  `heavylong`. The request and the gates are unchanged.
- It wrote `lvs.json` uncompressed (45 MB). It was gzipped with `gzip -9n`
  after collection.
- `port-aliases.txt` was produced after collection, from the committed report
  and netlist, by `layout/lvs/port-aliases.py`.

The fleet's `klt-lvs` job kind was tried first and not used: its image pins klt
0.10.9, not this repo's 0.10.14, and that klt
rejected a field the pinned klt accepts.
