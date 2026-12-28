#!/usr/bin/env bash
#
# rtl/synth/records/20261228-tds-20ns/area.sh -- standard-cell area of gate-level
# netlists by ONE method, so the baseline and the variants of this record compare.
#
#   ./rtl/synth/records/20261228-tds-20ns/area.sh NETLIST... > area.txt
#
# Method: Yosys `stat -liberty` against sky130_fd_sc_hd__tt_025C_1v80.lib with
# `-top npu_top`, the call `klt synthesize` derives its `area_um2` from (the
# baseline's row reproduces that envelope's figure). Only cells in that liberty
# count: the SRAM macro is a blackbox outside it and contributes 0, so every
# figure is NPU logic and bank hold registers, **macros excluded**. A synthesized
# netlist declares no macro module of its own, so the committed blackbox
# declaration is read beside it. Area is a pre-place figure; it is not a
# placement, density or signoff result.

set -uo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${HERE}/../../../.." && pwd)"
. "${REPO_ROOT}/flow/runner-lib.sh"

runner_require_tools yosys sha256sum
runner_check_pins
LIB="${PDK_ROOT_RESOLVED}/${PDK_VARIANT}/libs.ref/sky130_fd_sc_hd/lib/sky130_fd_sc_hd__tt_025C_1v80.lib"
BB="${REPO_ROOT}/rtl/synth/records/20261115-sky130-hd/sky130_sram_4kbyte_1rw1r_32x1024_8_blackbox.v"
[ -f "${LIB}" ] || { echo "error: ${LIB} not found" >&2; exit 2; }
[ -f "${BB}" ] || { echo "error: ${BB} not found" >&2; exit 2; }

echo "yosys $(yosys -V)"
echo "liberty ${PDK_VARIANT}/libs.ref/sky130_fd_sc_hd/lib/sky130_fd_sc_hd__tt_025C_1v80.lib sha256:$(sha256sum "${LIB}" | cut -d' ' -f1)"
echo "method: stat -liberty -top npu_top (standard cells only; the SRAM macro is a blackbox outside the liberty and counts 0)"

STATS="$(mktemp -d)"
for N in "$@"; do
  A="$(cd "$(dirname -- "${N}")" && pwd)/$(basename -- "${N}")" || exit 2
  REL="$(realpath --relative-to="${REPO_ROOT}" "${A}")"
  yosys -q -p "read_liberty -lib ${LIB}; read_verilog -lib ${BB}; read_verilog ${A}; hierarchy -check -top npu_top; tee -q -o ${STATS}/stats.json stat -liberty ${LIB} -json -top npu_top" \
    || { echo "error: yosys stat failed on ${REL}" >&2; FAIL=1; continue; }
  jq -r --arg n "${REL}" --arg s "sha256:$(sha256sum "${A}" | cut -d' ' -f1)" \
    '.modules | to_entries[] | select(.key | endswith("npu_top")) | .value
     | "netlist \($n) \($s)\n  area_um2 \(.area)"' "${STATS}/stats.json"
done
rm -rf "${STATS}"
exit "${FAIL}"
