# Post-route corner timing, 8 × 8

The routed array misses both 50 MHz and 25 MHz. At the slow standard-cell
corner, the controller-to-requantizer path needs 42.974 ns, giving a
**setup-only upper bound of 23.27 MHz** under the modeled conditions.
**This is not a reliable bound in either direction:** the same reports show
[max-transition and max-capacitance violations](#electrical-limit-checks),
up to 12.2 ns over the transition limit at SS.
Hold fails at both tested periods. A closing frequency is unverified.

## Timing on the fixed route

Each row uses the same nominal interconnect SPEF and TT analytical SRAM
Liberty. Slack is in ns. Counts are the native report's setup and hold
violations. The 40 ns run changes only the clock period on the 8 × 8 route.

| Standard-cell corner | Period (ns) | Setup slack | Setup violations | Hold slack | Hold violations |
|---|---:|---:|---:|---:|---:|
| ss_100C_1v60 | 20 | −22.974 | 150 | −2.85309 | 1,110 |
| tt_025C_1v80 | 20 | −0.02844 | 4 | −1.61218 | 1,111 |
| ff_n40C_1v95 | 20 | +5.75095 | 0 | −1.11002 | 1,111 |
| ss_100C_1v60 | 40 | −2.97399 | 30 | −2.85309 | 1,110 |
| tt_025C_1v80 | 40 | +11.6343 | 0 | −1.61218 | 1,111 |
| ff_n40C_1v95 | 40 | +15.7509 | 0 | −1.11002 | 1,111 |

At 20 ns the slow and typical worst setup paths run from `act_shift[0]`
to `rq_word[27]` and `rq_word[24]`, respectively. The worst hold path
at every corner runs from `wb_dat_i[2]` to bank 2's `din0[2]`.
The slow-corner setup bound follows from a same-edge register path that
misses at both periods. A frequency change alone leaves the observed
same-edge hold violations in place. The fast-corner worst setup path
starts at bank 1's falling-edge read output and uses the substituted model.
[20 ns report](sta-20ns.json) · [40 ns report](sta-40ns.json)

All six sessions report constrained timing, zero unconstrained endpoints and
zero unclocked registers. The propagated `clk` reaches 4,872 clock pins.
Maximum network latencies are 3.938 ns at SS, 2.182 ns at TT and 1.466 ns at
FF. The spec gives no external I/O timing budget. Both requests use 0 ns
input and output delays relative to `clk`, with no explicit output load or
clock uncertainty. Port-path slack therefore depends on these boundary
assumptions. [20 ns request](sta-20ns-request.json) · [40 ns request](sta-40ns-request.json)

## Electrical limit checks

Both reports record the same counts under `corners[].electrical_checks`.
Limits come from Liberty. Transition counts are pins; excess is the worst
amount over the limit.

| Standard-cell corner | Max-transition pins | Nets | Worst excess (ns) | Max-capacitance violations | Nets | Worst excess (pF) |
|---|---:|---:|---:|---:|---:|---:|
| ss_100C_1v60 | 1,804 | 261 | 12.18536 | 398 | 398 | 0.26284 |
| tt_025C_1v80 | 313 | 107 | 6.90952 | 239 | 239 | 0.22713 |
| ff_n40C_1v95 | 231 | 88 | 4.60072 | 206 | 206 | 0.19234 |

Minimum pulse width and minimum period have zero violations at every corner.
The census leaves some pins or checks without a limit; see `limit_census`.

The worst transition pin at SS and TT is the standard-cell input
`u_banks/_1542_/B` (13.685 ns against 1.5 ns at SS). On the 42.974 ns SS path
itself, the excess is small: inputs `u_rq/_27829_/B` and `u_rq/_27830_/B` are
over 1.5 ns by 0.061 and 0.078 ns ([engine log](20ns-ss_100C_1v60.log.gz)).
The much larger violations elsewhere make delays and path ranking less
trustworthy. Repair would also change the netlist and routing. The longest
path could therefore be shorter or longer than reported.

These results describe this route. They do not show an architectural limit.
The [route run](../../../records/20261229-spot-wide-west-channel/NOTES.md)
did run OpenROAD design and timing repair, but on placement-estimated
parasitics and without SRAM Liberty. It ran no repair on routed parasitics,
and antenna repair was disabled (`max_antenna_repair_iterations: 0`). Whether
a repaired route can meet 25 or 50 MHz has not been tested. That run's 7,794
max-transition and 646 max-capacitance violations used estimated parasitics,
so they are not directly comparable with the table above.

## Macro views and gaps

The extracted DEF and routed Verilog contain four
`sky130_sram_4kbyte_1rw1r_32x1024_8` instances, banks 0 through 3. Every
corner loaded the macro Liberty and each report has an empty
`blackboxed_cells` list. All four banks have timed hold endpoints in the
[20 ns SS engine log](20ns-ss_100C_1v60.log.gz). The standard-cell deck and macro Liberty hashes appear
under each corner's `deck` and `macro_liberties`.

- **TT** uses `sky130_sram_4kbyte_1rw1r_32x1024_8_TT_1p8V_25C.lib`,
  SHA-256 `6331177b66740e12cf677351ee8d767c0027f9ffc6ad73fb306907b7b4819364`.
  The source is VLSIDA/sky130_sram_macros at
  `965df150c754fe2b3f93a0bd1f9883eb114279b2`, config
  `configs/sky130_sram_4kbyte_1rw1r_32x1024_8.py`, with the local
  [generation overrides](../../../../flow/sram/gen_4kb_1rw1r_32x1024.py).
  OpenRAM 1.2.50 at `2f7b3866418ac1ce17ad959207a1489033d8c577` generated
  the analytical view. [Reuse lock](../../../../reuse.lock.json)
- **SS / G1** uses the SS standard cells with that same TT SRAM. The supplied
  SS macro view has a near-pole temperature scaling artifact and TT-identical
  setup/hold constraints. Slow-corner SRAM setup and access time remain unverified.
- **FF / G2** uses the FF standard cells with the TT SRAM. The supplied
  FF macro view also repeats the TT setup/hold tables. Fast-corner SRAM
  hold remains unverified. Both off-nominal views are pinned
  `usable_for_signoff: false`. [Corner generation record](../../../../flow/sram/records/20261114-gen-4kb-corners/notes.txt)

## Extraction and annotation

OpenRCX read the uncompressed item-2 DEF, nominal sky130_fd_sc_hd technology LEF,
standard-cell LEF and macro LEF. The pinned sky130A
`libs.tech/librelane/rules.openrcx.sky130A.nom.spef_extractor` supplies
capacitances, and `-lef_res` takes wire and via resistance from the
technology LEF. The extraction models 348,184 resistance segments and 515,162
coupling capacitors. Couplings below 0.1 fF are grounded. These are block
interconnect parasitics at nominal RC only. Macro-internal timing comes
from Liberty. [Extraction commands](extract.tcl) · [Extraction log](extract.log.gz)

All 69,370 SPEF nets correlate to the routed block. Of the 69,517 regular
DEF nets, the 147 absent from SPEF have zero terminals (8), one instance
terminal (137), or just a top-level port (2). OpenSTA's design-side
comparison matches 69,370 of 69,374 names. Its four missing names are
`VDD`, `VSS` and the two port-only address nets `wb_adr_i[0]` and
`wb_adr_i[1]`. Each address net has only its own `( PIN ... )` in the DEF.

Reading SPEF changes the delay fingerprint in every session, with zero
reader warnings. OpenSTA finds 780 unannotated drivers, including 778
floating or driver-only outputs, and zero partially annotated drivers. The
two unused address inputs remain on the full unannotated-driver list.
Native `annotation_complete` is **false** at every corner. The logs also
retain diagnostics from klt querying disconnected driver pins after the
SPEF read. Each report includes the complete lists under `spef_annotation`.

## Replay and handoff

From the repository root with the pinned host OpenROAD and sky130A installed,
run the following. It writes into a fresh directory under `layout/sta/build`.
The printed directory contains the SPEF for downstream SDF work, both native
reports, generated Tcl and full engine logs.

```sh
./layout/sta/records/20261230-post-route-nom/replay.sh
```

The script checks SHA-256 for the decompressed routed DEF and Verilog,
macro views, LEFs and rules before extraction. It restores the original
OpenRCX `*DATE` header on replay and verifies the entire 67,653,620-byte
SPEF against [spef.sha256](spef.sha256). Both STA runs read the tracked
`npu_top.def.gz` directly. Its compressed digest
`b5d6963e4b60f11b1e3b01a55325c5b51a5b3fb6a7ef61b63c2d2cac48e48563`
is the manifest's STA input hash. The uncompressed DEF and routed Verilog
match the [independent route reproduction](../../../records/20261230-spot-reproduce/NOTES.md).
[Input hashes](inputs.sha256)

OpenROAD `26Q3-1510-g6cb3f2b704` came from the linux/amd64 build of
`openroad/orfs@sha256:bb7f31697fb8466ab61852fc796376cc16d9df38f762ccb733218b8a5e55824b`.
The binary SHA-256 was `668caf253e5fa1cabe8dd4b4a642f4ae054377eb06269a0922b37dc4838568a1`.
Both runs used klt 0.10.14 and open_pdks `f6eeac7dad085ffcc829ccfd721f7b4ce39edcf7`.
The two reports and their compressed OpenROAD logs use the repository's
usual checkout/PDK path substitutions.

Item 5 cites the 20 ns STA report and the [27-pass RTL regression](../../../../verification/records/20261230-functional-verification-n8/functional-verification.json).
The 40 ns report characterizes fallback on this route. Both reports supply
the per-corner data for #48, with G1, G2 and annotation limits as above.
For #47 and #48, carry the
[electrical limit violations](#electrical-limit-checks) with these delays:
do not treat the SDF delays or the 23.27 MHz figure as characterized within
library limits.
