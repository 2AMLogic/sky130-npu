# Routed 8 × 8 workload regression at 20 ns

**Item 7 is unmet.** At the 50 MHz target, klt rejected both annotations
with exit 1 and 37 diagnostics each. Neither produced a functional report
with `environment.sdf.annotated: true`. All four selected tests reached the
first Wishbone ID read at each corner. Each read failed before the bench
loaded operands or compared a result with `expected_out.hex`.

| Standard-cell PVT | Tests passed | ID read (expected `0x4e505530`) | Native evidence |
|---|---:|---|---|
| SS, 100 °C, 1.60 V | 0/4 | `0x48500010` | [klt error](ss_100C_1v60/error.json) · [simulation log](ss_100C_1v60/test_icarus.log.gz) · [test results](ss_100C_1v60/results_icarus.xml.gz) |
| FF, −40 °C, 1.95 V | 0/4 | `0x48505738` | [klt error](ff_n40C_1v95/error.json) · [simulation log](ff_n40C_1v95/test_icarus.log.gz) · [test results](ff_n40C_1v95/results_icarus.xml.gz) |

These reads were observed with incomplete annotation. Their values cannot
establish functional behavior at either PVT. Increasing the clock period
would leave the same unsupported SDF paths. Only 20 ns was exercised.

The matched FF control changed one routed ACK delay. All four tests then
timed out waiting for ACK/ERR at address `0x0000`, versus the wrong ID
returned by the production SDF. The stimulus, 20 ns clock and scoring were
identical. klt again exited 1, reporting 36 annotation diagnostics against
37 for each production run. All three raw transcripts contain 23 `SDF ERROR`
lines and 17 VPI insertion errors. In the control, cocotb output split one
`SDF ERROR` line (for `klt_sdf_deferred_bus_ports.sdf:768955`), and klt
0.10.14 does not count a split line.
This demonstrates a response to the perturbation in the partial simulation.
The required passing production workload and accepted annotation are still
missing. [Control error](control-ff/error.json) · [simulation log](control-ff/test_icarus.log.gz) · [test results](control-ff/results_icarus.xml.gz).

## Inputs and scoring

The routed Verilog is the four-bank `npu_top_routed.v.gz` from the
[item-2 route](../../../layout/records/20261229-spot-wide-west-channel/).
Its uncompressed SHA-256 is
`936ca749faf73f5ac4c175925be335a18550b7aa33239c0912146dca6f727295`.
The [item-5 replay](../../../layout/sta/records/20261230-post-route-nom/replay.sh)
extracts nominal RC from that route's DEF and checks the SPEF against
`f8341c836e40784c47358176a34f52b013e0100db2a6bff3d1003704552a6e40`.
The [STA request](export.json) exports from that DEF and SPEF with a propagated
20 ns clock. The [export report](export-report.json) binds the geometry,
parasitics, corner Liberties and each SDF by SHA-256. Its local checkout
prefix is rendered as `<repo>`.

Each [SS](fv-ss_100C_1v60.json) and [FF](fv-ff_n40C_1v95.json) simulation
request selects the **typ** triplet member of its own PVT export.
SS uses 1.60 V at 100 °C and FF uses 1.95 V at −40 °C. Both files declare
`TIMESCALE 1ns`. The HDL unit/precision is 1 ns/1 ps. The bench requests
a 20 ns clock (the 50 MHz target), with `NPU_NETLIST=1` and `ARRAY_N=8`.
The routed module has no elaboration parameters. The cocotb seed is 1
and the bench seed is 2344049752.

| Selected test in `test_bitexact.py` | Committed workload |
|---|---|
| `test_workload_mm_smoke` | `mm-smoke` |
| `test_workload_mm_fc` | `mm-fc` |
| `test_workload_conv_3x3_a` | `conv-3x3-a` |
| `test_workload_conv_3x3_edge` | `conv-3x3-edge` |

Each test reads ID and CAP, runs the workload over Wishbone, and compares
every output byte with its committed `expected_out.hex` and the live integer
golden model. The filter covers the four reference workloads. It excludes
the separate directed and random regressions to bound gate-level simulation
time. Four suite cases require RTL hierarchy and four require the 4 × 4 array.
[Bench and vector hashes](simulation-inputs.sha256).

## Timing models

klt 0.10.14 and OpenROAD 26Q3-1510-g6cb3f2b704 produced the SDFs.
The requests select the pinned sky130A HD timing models via `pdk`;
klt enables `-gspecify -ginterconnect` in Icarus 13.0. Cocotb is 2.1.0.
[Simulation model hashes](pdk-models.sha256) · [Tool pins](../../../flow/toolchain.json) · [PDK pin](../../../flow/pdk.json).

Each export contains 203,795 IOPATH and 165,253 INTERCONNECT entries.
At the selected triplet member, 203,794 cell paths have a nonzero rise or
fall delay. The corresponding nonzero interconnect counts are 48,913 at SS
and 49,597 at FF. These are export counts. Each file also contains 10,634
SETUP, 10,634 HOLD and 9,744 WIDTH entries. Icarus does not enforce those
SDF timing checks. The requests leave klt's optional timing monitors off.

All four SRAM instances use the [pinned OpenRAM Verilog](../../../rtl/pdk/sky130/macro/sky130_sram_4kbyte_1rw1r_32x1024_8/sky130_sram_4kbyte_1rw1r_32x1024_8.v).
It samples inputs at the rising edge, invalidates the old output after 1 ns,
and returns read data 3 ns after the falling edge, using the model's
arbitrary `T_HOLD` and `DELAY`. It has no `specify` paths for the
256 per-bit SRAM clock-to-output entries in either SDF. The export uses
analytical TT SRAM Liberty at both PVT corners. Slow SRAM setup/access (G1)
and fast SRAM hold (G2) remain unverified.

The [post-route STA record](../../../layout/sta/records/20261230-post-route-nom/NOTES.md)
reports SS setup misses of 22.974 ns at 20 ns and 2.974 ns at 40 ns.
Hold fails at all three corners at both periods. Transition and capacitance
violations put delays outside the library limits. SPEF changes the delay
fingerprint but leaves 780 unannotated drivers. STA timing closure and SRAM
characterization remain separate from the functional measurements here.

## Where annotation stopped

* **Routed interconnect.** Icarus reported 17 failed connections at each
  corner. Eleven feed requantizer flop D pins over bit-selects of internal
  wires. For example, `u_rq/_14510_.Y` and `u_rq/_28709_.D` both connect
  to bit 0 of `u_rq/_14041_`. The SS export assigns 0.001 ns to that
  connection. Six more failures fan out from `wb_adr_i[14]`,
  `wb_adr_i[15]` and `wb_sel_i[0]`. The log contains a VPI insertion error
  and a corresponding SDF error for each failed connection. The native
  error envelopes separately count 5,929 SS and 5,837 FF internal-bus
  connections that klt removed because every delay was zero.
  [Pinned klt annotation limits](https://github.com/2AMLogic/klayout-tools/blob/v0.10.14/docs/cli/functional-verification.md#sdf-back-annotation-optionssdf).
* **SRAM and the remainder of the file.** The parser rejected the first
  bank's `(IOPATH clk0 dout0[0] ...)` at line 768564 of
  `klt_sdf_safe.sdf` and reported an invalid DELAYFILE. That read stopped
  with 50,510 IOPATH entries at or after the rejected entry, including
  50,254 standard-cell paths. The pinned SRAM behavior was compiled,
  but its TT Liberty clock-to-output delays could not be applied.
* **Timing checks.** Each native error counts all 4,868 TIMINGCHECK
  sections as dropped. Icarus printed unsupported-check warnings for
  3,732 sections before the parse error. No setup/hold monitor evaluated
  a check. The STA record supplies the independent setup and hold results.

Qualifying evidence still requires supported cell and nonzero interconnect
delays to survive annotation, four bit-exact workload passes at each
required PVT, and a passing production workload for the sensitivity
comparison. The error envelopes, build and simulation transcripts and
cocotb XML are retained for both corners. Each corner's `run-files.sha256`
binds these files to the original request, raw SDF and Icarus build inputs
in the scratch directory. The compressed transcripts and XML verify against
their recorded hashes after decompression.

## Replay

From the repository root with the [pinned tools and PDK](../../../flow/README.md),
run the two commands below. Pass the directory printed by the first command
to the second. Each writes a fresh directory under `layout/sta/build/`.

```sh
layout/sta/records/20261230-post-route-nom/replay.sh
verification/records/20261230-post-layout-n8/replay.sh layout/sta/build/post-route.XXXXXXXX
```

The second command verifies the handoff and simulation input hashes,
exports the SDFs and compares them to [the recorded timing bytes](sdf-timing.sha256)
with only OpenSTA's run-specific DATE line excluded from the comparison.
It passes the complete newly exported SDF to klt. For a qualifying run, klt writes the report to stdout
(`report-<corner>.json`). In this run stdout was empty, and klt wrote the
native error envelope to stderr (`sim-<corner>.err`, archived here as
`<corner>/error.json`). Build and simulation logs are in `sim-<corner>/`.
The replay returns nonzero after attempting both corners.

To reproduce the matched control, set `out` to the second command's output
directory. The [patch](ack-rise.patch) changes only the rising interconnect
delay from the ACK register's Q to the `wb_ack_o` port, from 0.009 ns to
10,000 ns. The falling delay stays 0.009 ns. The Wishbone master times out
after 200 cycles (4,000 ns). The [control request](fv-control-ff.json)
differs from its FF production request only in the SDF filename.

```sh
record=verification/records/20261230-post-layout-n8
patch --fuzz=0 -o "$out/export/control-ff.sdf" \
    "$out/export/npu_top.def.ff_n40C_1v95.sdf" < "$record/ack-rise.patch"
cp "$record/fv-control-ff.json" "$out/"
fv_spec=$(jq -er '.klayout_tools.pypi | sub("=="; "[functional-verification]==")' flow/toolchain.json)
uvx --from "$fv_spec" klt functional-verification "$out/fv-control-ff.json" \
    --format json -o "$out/sim-control-ff" > "$out/report-control-ff.json" 2> "$out/sim-control-ff.err"
```
