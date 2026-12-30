# Structural power delivery on the routed NPU

klt 0.10.14 (KLayout 0.30.14) reports `erc_status: clean` with zero
findings on the item 2 stream, including all four OpenRAM banks. Each row
below is one labelled electrical island. VDD and VSS are separate on the
metal stack and the substrate short check passed. Two full runs reproduced
the same JSON byte for byte. [ERC report](erc.json.gz) · [Supply spec](../../erc-spec.json)

| Routed net (met5) | Standard-cell rail (li1/met1) | SRAM ring (met3/met4) |
|---|---|---|
| VDD | VPWR | vccd1 |
| VSS | VGND | vssd1 |

The [P&R response](../20261229-spot-wide-west-channel/par.json) records the
PDN enabled, 28,747 placed `sky130_fd_sc_hd__tapvpwrvgnd_1` cells and straps
on met1, met4 and met5. The ERC spec traces poly, li1 and all five metals
through licon1, mcon and via1–via4. The [item 4 LVS report](../20261230-lvs/lvs.json.gz)
records `power_connectivity.status: match` for the cell and macro supplies.

The two ties use the dedicated Sky130 tap layer (65/44). The n-well tie
requires n+ implant (93/44) inside drawn n-well (64/20) and a licon1 contact
to li1 on VDD. The substrate tie requires p+ implant (94/20) outside drawn
n-well and a licon1 contact to li1 on VSS. The curated Sky130 deck supplies
the deep-n-well isolation rule for the substrate check. The well pins VPB
and VNB are body labels. ERC checked both ties and recorded 1,832 well
bodies and five substrate bodies (one shared and four isolated). Each
region has at least one tap connected to its declared rail.

## Coverage

`erc_coverage.checked_by_well_assertion` lists `substrate_tap` because the
spec defines the substrate as the top-cell extent minus drawn n-well.
The deck derives the four isolated bodies from the drawn deep n-wells and
their enclosing n-well rings. The report lists zero skipped connectivity
checks. Its island counts cover labelled rails. Unlabelled metal fragments
are unmeasured because the routing layers also carry signals.

With `provenance.deck.name` set to `sky130` (SHA-256
`e11392e92a6911256ea6c4e446ac0595a4432d1dd01187477aaac85647ba2db0`),
`erc_coverage.layers_in_stream_without_declaration` lists
`64/5`, `64/59`, `65/5` (well and tap labels), `66/83` (poly model),
`67/16`, `68/16`, `69/16` (li1, met1 and met2 pin purposes), and
`83/44` (text). The stack traces the corresponding routing metal on its
drawing purpose.

## Reproduce

Run from the repository root with the klt release in `flow/toolchain.json`.
The full check took 32 minutes. With `--findings-only` a clean ERC result
exits 4 and reports `status: not_checked` for antenna ratios.

```sh
set -e
klt erc --validate-spec layout/erc-spec.json
report=$(mktemp)
rc=0
klt erc layout/records/20261229-spot-wide-west-channel/npu_top.gds.gz \
  layout/erc-spec.json --top npu_top --deck sky130 --findings-only --compact \
  --format json > "$report" || rc=$?
test "$rc" -eq 4
gzip -dc layout/records/20261230-erc/erc.json.gz | cmp - "$report"
klt erc --check layout/records/20261230-erc/erc.json.gz --format json
klt signoff --manifest manifests/sky130-npu.json \
  --check manifests/sky130-npu.signoff.json --format json
```
