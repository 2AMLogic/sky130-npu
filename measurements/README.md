# measurements

- [`characterization.md`](characterization.md): per-spec-row results for the
  routed 8 x 8 `npu_top`, with timing, area and power per corner. It is the
  T1 item 8 report. It records misses and gaps; it is not a pass.
- `gen_characterization.py`: renders that report from committed records.
  `--check` fails if the report is stale. Do not edit the report by hand.
  To quote a newer record, change its path at the top of the script.
