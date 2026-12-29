# rtl/synth

Synthesis of the NPU at the target size (`ARRAY_N = 8`, the default).

| File | What |
|---|---|
| `synth-request.json` | `klt synthesize` request for the target size (`ARRAY_N = 8`, set in `parameters`), mapped to `sky130_fd_sc_hd` at `tt_025C_1v80`. It sets `defines.NPU_SRAM_MACRO` so `npu_sram_bank.v` selects its macro wrapper, and declares the 1024 x 32 macro in `macros` (LEF only, no `lib`), so klt generates the `(* blackbox *)` declaration from the LEF pin list. Needs klt 0.9.1 or newer (`request.defines`). Run with `--pdk sky130A`. |
| `synth.sh` | Generic Yosys `synth` (no cell library): `./synth.sh 8 core` or `full` |
| `current-netlist.sh` | prints the path of `npu_top_synth.v` in the record `synth-request.json` writes to (`.outputs.dir`). It supplies the default netlist to `layout/run.sh`, `layout/sta/run.sh`, `verification/check_mutation_gl.sh` and the gate-level command in `verification/README.md`. `--relative` prints the repo-relative path |
| `records/20261020-yosys-generic/` | `stat` output of three runs, append-only |
| `records/20261027-sky130-hd/` | first `klt synthesize` run (klt 0.8.1.dev55), from the former hand-written blackbox file `npu_sram_bank_bb.v` (since removed). Append-only, superseded by the next row. No runner or request reads it any more (#121); it is cited only by records and by `manifests/attestations/item-1.json`, the superseded item-1 attestation, itself kept as append-only evidence (the manifest cites `manifests/attestations/item-1-klt091.json`, which attests the next row) |
| `records/20261111-sky130-hd/` | Synthesized before #149. The [14/14 gate-level run](../../verification/records/20261113T155441Z-2441991e/record.json) identifies this netlist by SHA-256 prefix `0eef5aff`. The 20261114 and 20261115 records contain the same netlist bytes. The 20261111 and 20261114 synthesis envelopes differ only in `run_id`, record paths and `provenance.input.content_hash`. The superseded attestation `manifests/attestations/item-1-klt091.json` cites the 20261111 record. |
| `records/20261114-sky130-hd/` | the `klt synthesize` run taken for #149, which deleted an unreferenced `localparam` from `npu_requant` and demoted `npu_ctrl`'s `REQ_LAT` to a `localparam`. Append-only, superseded by the next row. Its `npu_top_synth.v` is byte-identical to that row's (sha256 `0eef5aff…`); the two envelopes differ only in `run_id`, the record paths and `provenance.input.content_hash`. Now cited only by records and by `manifests/attestations/item-1-klt091-20261114.json`, the superseded item-1 attestation |
| `records/20261115-sky130-hd/` | the `klt synthesize` run of the RTL as it stood before #265. Append-only, superseded by the next row. Now cited only by records and by `manifests/attestations/item-1-klt091-20261115.json`, the superseded item-1 attestation |
| `records/20261228-sky130-hd/` | Synthesized after the STATUS event precedence fix (#265). Netlist SHA-256 prefix `63d5d224`, 70 676 instances, logic area 567 284 µm². |
| `records/20261228-tds-20ns/` | #264 side measurement of the RTL at `0cfdfbb`, using `20261115-sky130-hd` as its baseline. klt 0.10.14 mapped the same sources with a 20 ns target alone, with `preplacement_repair`, and with `arithmetic.adders`. [Results and reproduction notes](records/20261228-tds-20ns/NOTES.md). Append-only |
| `records/20261229-sky130-hd/` | The current synthesis record for immediate restart after reset (#281). Includes the gate-level netlist, synthesis report, generated macro blackbox, scripts, logs and tool versions. |
| `records/20261229-tds-20ns-combined/` | #278 side measurement of the RTL at `0cfdfbb`: `arithmetic.adders` and `preplacement_repair` in one 20 ns run. Selects no netlist. [Results and reproduction notes](records/20261229-tds-20ns-combined/NOTES.md). Append-only |

## Recorded sky130 netlist (`records/20261229-sky130-hd/`)

The current record includes the accumulator clear pipeline in `npu_array` (#281).
Reproduce it from the repo root with
`klt synthesize --pdk sky130A --yosys-timeout-s 900 --format json rtl/synth/synth-request.json`
(klt 0.10.14, Yosys 0.67+post, open_pdks `f6eeac7`,
`sky130_fd_sc_hd__tt_025C_1v80`). The report gives 70 695 instances and
`area_um2` 567 624 (macros excluded). The limits listed below apply to it too.
Gate-level test coverage for this netlist (SHA-256 prefix `51c59380`) is in
[verification/README.md](../../verification/README.md#gate-level-run-pre-layout-functional-macro-verilog-model).

**Freshness**: `klt synthesize --pdk sky130A --check
records/20261229-sky130-hd/synth-report.json synth-request.json`. It is the
`check` of the item-1 inventory (`manifests/inventories/item-1.json`). After an
RTL change, make a new dated record and re-attest; do not edit this one.

## Earlier record (`records/20261115-sky130-hd/`)

`klt synthesize --pdk sky130A --format json rtl/synth/synth-request.json`
(klt 0.9.1, Yosys 0.67+post, open_pdks `f6eeac7` from `~/.ciel`,
`sky130_fd_sc_hd__tt_025C_1v80`), one local run. 70 823 instances,
the four `npu_sram_bank` instances each holding one
`sky130_sram_4kbyte_1rw1r_32x1024_8` black box (envelope `blackbox_modules`).
Read it with these limits:

- **Blackbox area is excluded from `area_um2`.** The macros contribute no
  area here; the figure is NPU logic and the bank hold registers only.
- **No timing is claimed.** `clock_period_ns` is null; the envelope's
  `timing.critical_path_ps` is ABC's internal estimate, not STA, and there is
  no macro Liberty view behind it.
- Not a P&R, area or signoff result.

The 20261115 run was taken for #157, which deleted the two remaining
unreferenced `localparam`s (`AW` in `npu_ctrl`, `OW` in `npu_host`). Its
`npu_top_synth.v` is **byte-identical** to the 20261114 netlist (sha256
`0eef5aff…`), as are `npu_top_stats.json`, the cell lists, the generated blackbox
and `npu_top_abc.constr`; the two envelopes differ only in `run_id`, the record
paths and `provenance.input.content_hash` (the RTL bytes). That is the measured
form of "an unreferenced `localparam` emits nothing" — the record exists because
the freshness check hashes the RTL, not because the hardware moved.

One host note for reproducing the run: the yosys 0.67 ↔ `yosys-abc` pair
installed on the 2026-11-15 build worker deadlocks in ABC's script handshake
(this abc build echoes the `source` command in a mangled form yosys's
`read_until_abc_done` never recognizes, so yosys waits forever on abc's
stdout). The recorded run drove the same pinned `yosys`/`yosys-abc` binaries
through a thin stdout filter that injects the one prompt line yosys expects;
no synthesis input, script or binary changed, and the byte-identical netlist
above is the cross-check. Filed upstream as
[2AMLogic/klayout-tools#5830](https://github.com/2AMLogic/klayout-tools/issues/5830).

The 20261111 run reproduces the 20261027 run's `instance_count` (70 823), `area_um2`,
`sequential_area_um2`, per-cell-type counts and `blackbox_modules` exactly; only the
blackbox's origin differs (generated from the LEF, with `vccd1`/`vssd1` power pins, instead
of a hand-written declaration). The envelope also gains `defines` and `macros`.

The two netlists are **not** interchangeable downstream, though: the macro
instance inside `npu_sram_bank` is named `u_macro` in the 20261027 netlist and
`\genblk1.g_macro.u_macro` in this one, so the hierarchical paths in
`layout/par-request.json` (`macros[].instance`) differ. Pointing P&R at the
wrong one is not silent — OpenROAD stops with `[ERROR MPL-0020] Couldn't find a
macro named ...`.

## Recorded estimate (`records/20261020-yosys-generic/`)

Yosys 0.67+post (`b8e7da6`), `synth -flatten`, generic gate library. These are
**estimates**: Yosys-internal gate counts, not sky130 cells, not area, not timing,
not signoff, and not a measurement.

| Run | Cells | Flip-flops | Note |
|---|---|---|---|
| N = 8, behavioral SRAM model included | 799 023 | 135 776 | Completes in 345 s, 2.3 GB. About 131 k of the flops are the 16 KB of SRAM. |
| N = 8, `npu_sram_bank` as a black box (4 instances) | 67 262 | 4 448 | NPU logic only; completes in 280 s, 340 MB. |
| N = 4, `npu_sram_bank` as a black box (2 instances) | 31 796 | 1 664 | NPU logic only; completes in 223 s, 170 MB. |

Reading it: the SRAM as flops dominates and says nothing about the macro; the
logic-only row is the one to compare across sizes. Mapping to sky130 cells and
any area figure wait on the `klt synthesize` run and on a macro view.
