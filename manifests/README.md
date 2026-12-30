# manifests

This block's **graded** gap-to-T1 state, from `klt signoff`
([klayout-tools](https://github.com/2AMLogic/klayout-tools)).

- **`sky130-npu.json`**: the block manifest. `block: sky130-npu`,
  `kind: digital`. Item 6 is discharged by a recorded `not_applicable`
  statement (below). The manifest's `evidence` block names each cited
  envelope, and is the only place that list is kept (a copy here goes stale on
  every re-attestation). Items 3 and 5 have cited evidence and grade
  `unmet / check_failed`: item 3 because the routed stream has DRC violations,
  item 5 because post-route timing fails. Items 4 and 11 are `met`. The
  [supply ERC record](../layout/records/20261230-erc/NOTES.md) gives the
  item 11 coverage and reproduction commands. Every uncited item also grades
  `unmet`, so `tier` is `null`.
- **`spec-rows.json`**: the ratified target spec for item 6, one `id` per row
  of `spec/npu.md` section 1 (a slug of the Parameter column, since the table
  has no id column).
- **`item6-na-statement.json`**: exactly one `{id, class, reason}` per spec
  row, saying why that row is not statistical. The ratified spec has no
  accuracy, offset or matching row, so item 6 is `not_applicable`, never
  omitted.
- **`inventories/`** and **`attestations/`**: the item-10 inventory (README,
  LICENSE, both workflows, plus the golden-model tests) and the envelope
  `klt signoff --attest 10` produced from it. Regenerate after any edit to an
  inventoried file, with the pinned klt as below:
  `klt signoff --attest 10 --inventory manifests/inventories/item-10.json -o manifests/attestations/item-10-klt<pin>-<UTC timestamp>.json`
  — the `-o` path above is an illustrative placeholder, not a path to write:
  choose a new, not-yet-used filename by the rule in **Attestation filenames**
  below, never one that already exists (earlier attestations stay as evidence).
  Then point the manifest's item-10 citation at that new file and re-render
  the report. The cited `content_hash` is the inventory's sha256 (below), so
  it changes only when the inventory itself does, not when an inventoried file
  is edited. CI reads the cited path back out of the manifest
  (`.evidence["10"].file`) and runs the same command with `--check`, so the
  citation moves in one place only.
  The item-9 inventory lists the testbenches (bit-exact, golden-model,
  mutation check, runner, verification workflow), a
  `cold_start` that builds a fresh venv and runs `verification/README.md`
  "Cold start" (runner at `ARRAY_N=8`, then the mutation check) with records
  and build output in a temp dir, and the pins (open_pdks `f6eeac7`, Icarus
  13.0, cocotb 2.0.1). Any later item that adds a bench (items 3 to 7 flow
  benches) must add it to `inventories/item-9.json`, and **any edit to a file
  the inventory already lists** (a testbench, the runner, the verification
  workflow) makes the committed attestation stale too — in both cases re-attest
  with
  `klt signoff --attest 9 --inventory manifests/inventories/item-9.json -o manifests/attestations/item-9-klt<pin>-<UTC timestamp>.json`
  — again an illustrative placeholder, chosen by the same rule in
  **Attestation filenames** below and never an existing file (earlier
  attestations stay as evidence). Then point the
  manifest's item-9 citation at that new file and re-render the report — the
  cited `content_hash` follows the same inventory-sha256 rule as item 10
  above. Item 9 also inventories the post-route replay and its extraction and STA
  inputs. Its per-bench cold start runs the pinned host OpenROAD and sky130A.
  CI does not re-attest item 9, so a stale member surfaces only as a changed
  item-9 row in the report diff.
- **Attestation filenames.** `item-<n>-klt<pin>-<date>.json`, where `<pin>`
  is the klt pin from `flow/toolchain.json` with the dots dropped (`0.9.1` ->
  `klt091`), and a second re-attestation on a date already taken extends
  `<date>` to a full UTC timestamp (`YYYYmmddTHHMMSSZ`) rather than
  overwriting the file that is already recorded evidence. The command examples
  above spell their `-o` argument `<pin>`/`<UTC timestamp>` for this reason:
  substitute a filename no file in `attestations/` already has. Nothing parses
  these names; the manifest's `evidence` block is what binds a report to an
  envelope, and is the only place one is named.
- **Item 5** combines the passing 8 × 8 RTL regression with the 20 ns
  routed STA report. The functional citation pins the eight RTL source files
  as a set. The STA citation pins the tracked `npu_top.def.gz` bytes read
  by OpenROAD. The [timing record](../layout/sta/records/20261230-post-route-nom/NOTES.md)
  gives the decompressed DEF hash, the SPEF hash, and the 40 ns fallback on
  the same route. Item 5 grades `unmet`.
- **Item 2** (layout) is attested from the committed routed stream, with the
  declared checks in `inventories/item-2.json`: a second run's stream is
  identical, the routed request and netlist are still the current ones, and
  the macro supplies are continuous. CI does not re-run them, and the manifest
  grade re-hashes only the stream, so a new netlist or request shows up only as
  exit 3 from
  `klt signoff --attest 2 --input layout/records/20261229-spot-wide-west-channel/npu_top.gds.gz --inventory manifests/inventories/item-2.json --check manifests/attestations/item-2-klt01014-20261230.json`.
  A change to either needs a new route before a new attestation. The item 3, 4
  and 11 reports must be run on that same `.gds.gz` file.
- **Item 7** records a hash-bound gap under `spec_rows`. Pinned klt
  returned native annotation errors at SS and FF. At 20 ns every workload
  stopped at the ID read, and the matched FF control timed out. The [post-layout
  record](../verification/records/20261230-post-layout-n8/NOTES.md) contains
  the errors, logs, inputs and replay. The T1 tracker (#4) retains the gap.
- **Item 8** (characterization) is attested from `inventories/item-8.json`
  over [`measurements/characterization.md`](../measurements/characterization.md)
  and the records it cites. `met` grades the report, not the design: the report
  records the timing, DRC, LVS, SRAM-view and power misses and gaps. The cited
  `content_hash` is the inventory's sha256, so the signoff workflow also runs
  the generator's `--check` and `klt signoff --attest 8 --check`. A change to
  any input of the report (including the RTL sources, `reuse.lock.json` or the
  item 3, 4 or 5 grade or report) needs: `python3 measurements/gen_characterization.py`,
  then
  `klt signoff --attest 8 --inventory manifests/inventories/item-8.json -o manifests/attestations/item-8-klt<pin>-<UTC timestamp>.json`,
  then point the manifest's item-8 citation at the new file and re-render the
  report.
- **Item 3** (DRC) cites the native Sky130A deck report on the item 2 stream.
  The [layout record](../layout/records/20261229-spot-wide-west-channel/DRC.md)
  gives the findings and reproduction commands. The [coverage disclosure](../layout/README.md#routed-block-drc)
  gives the scope. For the verbatim grade below, klt must be able to read
  the pinned deck to reproduce `deck_drift.state: current`. The signoff
  workflow fetches the original deck file and verifies it and the stream
  with `klt drc --check` before grading.
- **Item 1** (design sources) is attested from `inventories/item-1.json`: the
  RTL, the synthesis request and the `klt synthesize` netlist in
  `rtl/synth/records/20261229-sky130-hd/` (SRAM macro as a black box generated from its LEF; see
  `rtl/synth/README.md`). Its freshness check is `klt synthesize --pdk sky130A
  --check <report> <request>`, which needs the sky130A PDK locally. The
  manifest grade re-hashes only the inventory, so an RTL edit without a new
  netlist shows up as exit 3 from `klt signoff --attest 1 --inventory
  manifests/inventories/item-1.json --check manifests/attestations/item-1-klt091.json`,
  not as a changed row in the report. CI does not run it (no PDK there). The
  cited `content_hash` for items 1, 9 and 10 is the inventory's sha256 (the
  envelope's `provenance.input.content_hash`), not the envelope file's.
- **`sky130-npu.signoff.json`**: the committed output of
  `klt signoff --manifest manifests/sky130-npu.json --format json`, verbatim.
  This is the verdict of record for the block's gap to T1.

## Keeping item 6 in step with the spec

`spec-rows.json` **must change whenever `spec/npu.md` section 1 gains or loses
a row**, and `item6-na-statement.json` must then gain or lose the matching
entry. Then update the two `content_hash` values in `sky130-npu.json`
(`sha256sum` of each file) and regenerate the report. Editing either document
without updating its hash grades item 6 `unmet` / `stale_evidence`; a statement
that does not match the spec rows is rejected by the grader.

## Regenerate

Use the klt release pinned in `flow/toolchain.json` (the repo's single klt
pin, which `.github/workflows/signoff.yml` reads too), in a throwaway
environment rather than a host-wide install:

```
uvx --from "$(jq -r .klayout_tools.pypi flow/toolchain.json)" \
  klt signoff --manifest manifests/sky130-npu.json --format json \
  > manifests/sky130-npu.signoff.json
```

Exit 3 is expected while any item is unmet and exit 0 means T1. Exit 1 or 2
is a failure.

`.github/workflows/signoff.yml` runs the same command on every push to `main`
and every pull request, and fails if the result differs from the committed
report.

## Bumping the klt pin

The pin lives only in `flow/toolchain.json`; nothing here carries a second
copy. A change to it lands together with a regenerated
`sky130-npu.signoff.json` in the same PR, because the pinned klt's bundled
checklist text is part of the report.
