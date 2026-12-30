# DRC on the routed `npu_top` stream, 2026-12-30

The [native DRC envelope](drc.json) records `status: violations` on the
item 2 GDS. The compressed stream's SHA-256 is
`b931ee5d109c4a768d2f6586a9aecdca1fe7f8d326cb5e49d448387d33120ba9`.
The deck's SHA-256 is
`caf4a6b08cb12f78d6bb2d120737424c786b3bae8d6489234b9b269e91107bfc`.
Klt 0.10.14 ran the native deck with standalone KLayout 0.30.12. Its
packaged checks used the KLayout 0.30.14 Python module.

| Native rule | Hierarchical markers | Finding |
| --- | ---: | --- |
| `psdm.1` | 22 | P-implant gaps in three OpenRAM periphery cell definitions |
| `via3.1` | 288 | Nonrectangular cuts where the block PDN meets existing macro cuts |
| `via3.1_a` | 768 | The same merged cuts violate the 0.2 µm minimum width |
| `via3.2` | 72 | Spacing below 0.2 µm, reported under the SRAM master (64) and the PDN via master (8) |
| `m2.x` | 3 | Two top-level input pins and one shape in the SRAM read controller have no adjacent via |

## SRAM implant spacing

The packaged Sky130 deck's `psdm.space.1` check found 172 gaps on the
complete routed block. All 172 bounding boxes match the [macro-only native
markers](../../../flow/sram/records/20261225-drc-lvs-4kb/drc-native-sram_exclude-false.json)
after transforming them through the placements in this GDS. Each bank
contributes 43. The table uses the cell in which the native deck reported
the gap and omits the common `sky130_sram_4kbyte_1rw1r_32x1024_8_` prefix.

| Cell | Markers per definition | Placements in the block | Flat markers |
| --- | ---: | ---: | ---: |
| `delay_chain` | 20 | 8 | 160 |
| `hierarchical_predecode2x4_0` | 1 | 8 | 8 |
| `control_logic_rw` | 1 | 4 | 4 |

For example, the marker at (25.055, 128.940)–(25.555, 129.200) µm in
`npu_top` spans a 0.260 µm gap against a 0.380 µm minimum. The report
traces it through the bank's `control_logic_rw/delay_chain` to `pinv_19`.
These gaps are in generated OpenRAM periphery, outside the bitcell core.
Moving the four banks or rerouting their signals preserves the gaps.

## Supply-ring corners and floating metal

The DEF places 32 instances of `via4_5_1740_1740_4_4_400_400` on the
VDD and VSS rings (four corners per ring per bank). Each adds a 4 × 4
via3 array where the macro GDS already has a 3 × 3 array. For example,
at bank 0's southwest corner, a macro cut occupies
(11.150, 52.890)–(11.350, 53.090) µm. A PDN cut starts 0.080 µm to its
right and above it. Both cuts are 0.200 µm square. Their union is stepped.

On GDS layer 70/44, the 288 macro cuts and 512 added cuts at those
corners each pass the rectangle, width and spacing checks in isolation.
Merging the two sets produces exactly the 288 `via3.1` bounding boxes
in the report and 768 minimum-width markers. The supply-continuity check
for item 2 still passes. A conducting connection can have a malformed cut.

Klt 0.10.14 generates a macro-grid connection from **each** supply port
layer in the LEF to the next strap layer. Here it adds both met3–met4 and
met4–met5 connections. The integration needs a way to connect the block
straps to the met4 ring while respecting the macro's existing met3–met4
cuts. A replacement route would need both DRC and the item 2 supply and
reproducibility checks. This would still leave the implant gaps to fix at
the macro source.

The two `npu_top` floating-met2 boxes at x = 2.000–2.140 and
2.920–3.060 µm, y = 0–0.485 µm coincide with the DEF pins
`wb_adr_i[0]` and `wb_adr_i[1]`. The host decodes word addresses.
The third box is in OpenRAM `control_logic_r` at
(13.990, 0)–(14.130, 42.620) µm in cell coordinates. Its electrical
function has not been established. The macro-only baseline had the
floating-metal checks disabled.

## Packaged deck coverage gap

The unrestricted `--deck sky130` run was stopped after 32 minutes during
`poly.endcap.diff.1`. Its [per-rule checkpoint](drc-curated-checkpoint.ndjson.gz)
holds two completed rules out of 167. `poly.width.1` found zero markers.
`poly.space.1` took 1,526 s and found 268,320. Every bounding box is
inside one of the four 81/2 core-marker rectangles. The native deck reported
zero `poly.2` or `poly.3` markers on this stream.

A separate two-pair control reproduces the scope difference. Use two
0.150 × 1.000 µm poly rectangles with a 0.175 µm gap, then repeat the
pair 3 µm to the right. Enclose only the first pair with layer 81/2.
The packaged `poly.space.1` check flags both pairs at its 0.210 µm
threshold. Native `poly.2` flags only the unmarked pair, and native
`poly.3` accepts the marked pair. This accounts for a deck limitation
independent of the reproduced periphery implant errors.

The checkpoint came from the following command, run from the repository
root. It contains partial findings. The native report is the completed
block run cited by the manifest.

```sh
KLT_DRC_CHECKPOINT="$PWD/curated-progress.ndjson" klt drc \
  layout/records/20261229-spot-wide-west-channel/npu_top.gds.gz \
  --deck sky130 --pdk sky130A --top npu_top --portable-paths --format json
```

## Reproduce

Run from the repository root with the klt release in `flow/toolchain.json`
and the sky130A installation in `flow/pdk.json`. Both commands read the
compressed bytes cited by T1 item 2.

```sh
record=layout/records/20261229-spot-wide-west-channel
gds="$record/npu_top.gds.gz"
deck="$HOME/.ciel/sky130A/libs.tech/klayout/drc/sky130A_mr.drc"

klt drc "$gds" --engine klayout --pdk sky130A --deck-file "$deck" \
  --top npu_top --deck-var top_cell=npu_top --deck-var feol=true \
  --deck-var beol=true --deck-var offgrid=true --deck-var seal=true \
  --deck-var floating_met=true --deck-var sram_exclude=false --deck-var thr=2 \
  --expect-rule-categories 261 --omit-deck-output --portable-paths \
  --timeout-s 8400 --format json

klt drc "$gds" --deck sky130 --pdk sky130A --top npu_top \
  --rules psdm.space.1 --portable-paths --format json
```

The [implant-spacing report](drc-psdm-space.json) is a one-rule diagnostic.
Its marker coordinates are in `npu_top` at 0.001 µm per database unit.
`klt drc "$gds" --check "$record/drc-psdm-space.json" --rerun --format json`
reproduced it with `status: match`.

The expected count of 261 also matches the native deck's
`--list-rule-categories` on an empty layout with the same rule switches.
The native run exited 3. Its freshness check
(`klt drc "$gds" --check "$record/drc.json" --format json`) exited 0
with `status: match`. See the [coverage disclosure](../../README.md#routed-block-drc).
