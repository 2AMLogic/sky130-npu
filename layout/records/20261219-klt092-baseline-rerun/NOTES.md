# 20261219-klt092-baseline-rerun -- same-host control for the keep-out comparison

Result: identical to the frozen baseline, `20261120-klt092-baseline`. Not
routed: `GRT-0116`, total overflow 3,229.

No lever is changed in this record. It exists to show that this host
reproduces the frozen baseline that `20261219-klt092-keepout-5` is compared
against.

`./layout/run.sh --record 20261219-klt092-baseline-rerun` produced this record
on 2026-12-19 with the committed `layout/par-request.json` (blob `acee86d8`),
which is the baseline record's request byte for byte. One local run, about 8
minutes. [Request](par-request.json) · [Tool versions](tool-versions.txt) · [Route log](openroad-f62afd6a400c451f9c3588ceb1bdd29a-stdout.log.gz) · [Raw GCell report](npu_top_route_congestion.rpt)

Against the frozen baseline record:

- `tool-versions.txt` and the request are identical.
- The raw congestion report is byte-identical (SHA-256 `21f1caac43f4d243f18ed4162717821b9a6624740b915d7366a78f5ca9f2b967`):
  3,220 GCell records summing to 3,229.
- The route-stage log is identical line for line, so the final `GRT-0096`
  table is: li1 0, met1 1,617, met2 1,451, met3 102, met4 59, met5 0, total
  3,229.
- The floorplan, place and CTS logs differ only in `Runtime` lines.
- The route metrics differ only in timer fields.
