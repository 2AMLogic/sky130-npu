# DRC and LVS baseline of the pinned 4 KB SRAM macro (issue #250, 2026-12-25)

Append-only. This is a macro-only baseline: nothing here fixes or waives a
finding, and **the macro is not signed off**.

| Check | Result |
|---|---|
| `sky130A_mr.drc`, `sram_exclude=false` | **violations: `psdm.1` x22 markers (43 flat), all in OpenRAM periphery** |
| `sky130A_mr.drc`, `sram_exclude=true` | 0 violations, but 16 categories checked no geometry (see below) |
| `klt drc --deck sky130` (curated) | **not run to completion** |
| LVS | **not run**: layout extraction did not finish |

## Inputs

- GDS: `rtl/pdk/sky130/macro/sky130_sram_4kbyte_1rw1r_32x1024_8/sky130_sram_4kbyte_1rw1r_32x1024_8.gds.gz`,
  uncompressed `sha256:44e7cccb2ce148376c84a440395aa8d6f545995b8565c5f2cfdf1289a034edf8`
  (decompressed into scratch; the committed file is unchanged).
- PDK: sky130A, open_pdks `f6eeac7dad085ffcc829ccfd721f7b4ce39edcf7`.
- Native deck: `sky130A_mr.drc`,
  `sha256:caf4a6b08cb12f78d6bb2d120737424c786b3bae8d6489234b9b269e91107bfc`.
- `klt` 0.10.8 (`klayout-tools==0.10.8`, the `flow/toolchain.json` pin, via
  `uvx`); standalone KLayout 0.30.12
  (`sha256:1e67b171e2582f584cff1e719244bc14a9f24dda04d3228cab1a1c0af4005395`).
- Curated deck: the `sky130` deck shipped in `klt` 0.10.8 (154 rules). No run
  finished, so no report records its hash.

## Native DRC

Deck variables: `feol=true beol=true offgrid=true seal=true floating_met=false
thr=2`, `sram_exclude` both ways. Commands: `scripts/run_drc.sh`. Each report
satisfies `--expect-rule-categories 256`. The floating-metal checks were not
run, and no density deck was run.

### Findings (`sram_exclude=false`)

Rule `psdm.1`, "min. psdm spacing in periphery: 0.38um". The reported psdm gap
is 0.26 um. Coordinates of all 22 markers are in
`drc-native-sram_exclude-false.json`; instance counts in
`marker-instances.txt`. Cell names drop the
`sky130_sram_4kbyte_1rw1r_32x1024_8_` prefix.

| Rule | Cell | Markers | Cell instances | Flat | Class |
|---|---|---|---|---|---|
| `psdm.1` | `delay_chain` | 20 | 2 | 40 | periphery error |
| `psdm.1` | `hierarchical_predecode2x4_0` | 1 | 2 | 2 | periphery error |
| `psdm.1` | `control_logic_rw` | 1 | 1 | 1 | periphery error |

All three are OpenRAM-generated periphery cells, outside the `areaid:ce`
(81/2) region. No marker is in the foundry bitcell (`openram_dp_cell`, 32768
instances) or its replica and dummy companions, so no "known core-cell
exception" class is used. No rule is left open. "Periphery error" means the
deck's periphery rule is broken in periphery geometry; electrical or yield
effect was not assessed.

### What `sram_exclude=true` actually did

The deck builds its `not_sram` layers by excluding cells matching
`*sky130_sram_*kbyte_*`. The **top cell of this macro matches**, so the whole
layout is excluded: `not_sram` holds 0 nsdm, 0 psdm and 0 nwell polygons
(of 181000 / 113444 / 45976; `sram-selection.txt`, `scripts/sel.drc`).

- With `sram_exclude=true`, `nsdm.1`-`nsdm.6a`, `psdm.1`-`psdm.6a` and
  `nsdm_psdm_overlap` (15 categories) run on empty layers. Its 0 violations,
  including the disappearance of the 22 `psdm.1` markers, is **not** evidence
  that the implant layers are clean.
- `nwell.6` uses `not_sram` regardless of the variable, so it checked nothing
  in **either** run.

Use the `sram_exclude=false` result as the baseline.

### Negative control

`scripts/plant.py` adds two met1 squares 0.10 um apart (`m1.2` is 0.14 um) to
the top cell of a scratch copy. With that copy as the input
(`scripts/run_planted.sh`, `drc-native-planted-spacing.json`) the deck reports
the 22 `psdm.1` markers plus exactly one `m1.2` at (3.400, 3.000)-(3.500,
3.400) um, which is the planted gap. Both `sram_exclude` runs also carried it
as `--negative-control` and recorded `passed`. The plant is top-level
geometry; it does not exercise an edit inside a library cell.

## Curated deck: not run to completion

`klt drc --deck sky130` did not finish, so it has **no result** (this is not a
clean verdict):

- Local, `klt` 0.10.8: stopped after about 65 min with 13 of 154 rules done;
  `poly.space.1` alone took 1559 s on a heavily loaded shared host
  (`curated-deck-progress.txt`). Local, host `klt`
  0.10.12.dev16+g9ff9a5764e1a: `poly.space.1` took 634 s; stopped.
- Batch backend: all four submissions of the macro were refused before launch
  (`batch_concurrency_cap` three times, then `batch_no_capacity`), each with
  `--wait-for-capacity 600`.

## Netlist and its tie to the committed GDS

The recorded generator run of 2026-11-07 did not keep the netlist, so it was
regenerated in scratch with `flow/sram/setup.sh --config
flow/sram/gen_4kb_1rw1r_32x1024.py` (same pinned toolchain and config; one
local job, 2775 s; `regen-stdout.txt`).

- Regenerated Verilog:
  `214e22b8ff07268f00fce58a628033e776a27fad2e332be68bb95252c6218c17`, equal to
  the pin. The TT Liberty also matches (`6331177b...`).
- Regenerated GDS (`dd0340c7...`) and LEF (`4da7fd78...`) do not match, as
  `views_note` predicts.
- Flat per-layer XOR of regenerated against committed GDS (`scripts/xor.py`,
  `gds-xor.json`): **text labels identical on every layer; geometry identical
  on every layer except 70/20 (met3, 45 polygons), 70/44 (via3, 68) and 71/20
  (met4, 42).**
- LVS netlist used: `regenerated.lvs.sp.gz`, uncompressed
  `sha256:8b0f3e4b2a4eb2f9e6a728bffb5729336ea14b6a03c3c0c15f1e97722bf185b2`.

**The tie between this netlist and the committed GDS is not established.** The
XOR shows the two layouts share everything up to met2/via2 and all labels, but
their met3/met4 connectivity was not proven equivalent.

## LVS

**Not run: no comparison was made, so there is no match or mismatch and this is
not clean.** `klt` 0.10.8 `klt lvs lvs-request.json` (engine `klayout`, curated
`sky130` extraction deck, reference read as `subckt-call`) was stopped by a
1100 s time bound (exit 124) with inline extraction still in
`l2n_extract_netlist`, which it had entered at 81 s (`lvs-stderr.txt`). No
report was written, so no extraction deck hash or netlist difference exists.

The request names `macro.gds` (the decompressed committed GDS) and
`ref.lvs.sp` (the decompressed `regenerated.lvs.sp.gz`) beside it. Whether the
curated deck can recognise the netlist's `sky130_fd_pr__special_nfet_latch` and
`special_pfet_pass` bitcell devices was not reached and is unknown.

## For items 3 and 4 (#44, #45)

A routed block containing this macro should be expected to show these `psdm.1`
markers, times four macros, under `sram_exclude=false`. Under
`sram_exclude=true` they disappear only because the macro is not looked at.
That expectation comes from the macro alone; no routed layout was checked.
