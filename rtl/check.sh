#!/usr/bin/env bash
#
# rtl/check.sh -- elaborate and lint the RTL with Icarus and Yosys.
#
#   ./rtl/check.sh              # N = 8 and N = 4 must pass, N = 6 and N = 16 must fail
#   ./rtl/check.sh 8 4          # only these sizes must pass; the negative cases still run
#
# The parameter is the only thing that changes between sizes. This is an
# elaboration/lint gate: it says nothing about functional correctness (that is
# the testbench issue's job).
#
# A stamped port points the gate at its own layout with two variables (relative
# values resolve against the repo root, absolute values are used as given):
#   NPU_RTL_DIR   the 7 PDK-independent files            (default: rtl)
#   NPU_PDK_DIR   npu_sram_bank.v and macro/*/*.v (default: rtl/pdk/sky130)

set -uo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(dirname "${HERE}")"
# The file set and the seam rule, in one place for every script that reads them.
. "${REPO_ROOT}/rtl/sources.sh"
npu_seam_dirs

mapfile -t SRC < <(npu_rtl_files "${RTL_DIR}"; npu_seam_file "${PDK_DIR}")
TOP=npu_top
GOOD=("$@"); [ "${#GOOD[@]}" -gt 0 ] || GOOD=(8 4)
BAD=(6 16)

FAIL=0
say() { printf '%s\n' "$*"; }

for tool in iverilog yosys; do
  command -v "${tool}" >/dev/null || { say "error: ${tool} not on PATH" >&2; exit 2; }
done

# Yosys takes the libraries as positional filenames. Give Tcl the same
# one-path-per-line RTL list as mapfile so read_verilog gets individual paths.
check_yosys() {
  local n="$1"; shift
  local define=""
  if (( $# )); then
    define=-DNPU_SRAM_MACRO
  fi
  YOSYS_RTL="$(printf '%s\n' "${SRC[@]}")" yosys -q -f 'verilog -sv -lib' "$@" \
    -p "tcl /dev/stdin ${define}" -p "chparam -set ARRAY_N ${n} ${TOP}; hierarchy -check -top ${TOP}" <<'TCL'
yosys read_verilog -sv -defer {*}$argv {*}[split $::env(YOSYS_RTL) "\n"]
TCL
}

for n in "${GOOD[@]}"; do
  if iverilog -g2012 -Wall -P"${TOP}.ARRAY_N=${n}" -s "${TOP}" -o /dev/null "${SRC[@]}" \
     && check_yosys "${n}"; then
    say "PASS  ARRAY_N=${n}: iverilog + yosys hierarchy -check"
  else
    say "FAIL  ARRAY_N=${n}: expected to elaborate"; FAIL=1
  fi
done

# Check the ARRAY_N=8 macro view. Its 1024-word model ships with the block.
# Icarus elaborates the macro's behavioral model; Yosys reads it with -lib (ports
# only, body ignored), as a blackbox: the distro Yosys in CI aborts in
# kernel/fmt.cc on the model's $display calls, and the synthesis flow treats the
# macro as a blackbox anyway.
n=8
if MODELS="$(npu_macro_models "${PDK_DIR}")" \
   && mapfile -t MACRO_V <<<"${MODELS}" \
   && iverilog -g2012 -Wall -DNPU_SRAM_MACRO -P"${TOP}.ARRAY_N=${n}" -s "${TOP}" -o /dev/null "${SRC[@]}" "${MACRO_V[@]}" \
   && check_yosys "${n}" "${MACRO_V[@]}"; then
  say "PASS  ARRAY_N=${n}: synthesis view (-DNPU_SRAM_MACRO over the macro) elaborates"
else
  say "FAIL  ARRAY_N=${n}: synthesis view (-DNPU_SRAM_MACRO over the macro) expected to elaborate"; FAIL=1
fi

for n in "${BAD[@]}"; do
  if iverilog -g2012 -P"${TOP}.ARRAY_N=${n}" -s "${TOP}" -o /dev/null "${SRC[@]}" >/dev/null 2>&1; then
    say "FAIL  ARRAY_N=${n}: iverilog accepted an unsupported size"; FAIL=1
  elif check_yosys "${n}" >/dev/null 2>&1; then
    say "FAIL  ARRAY_N=${n}: yosys accepted an unsupported size"; FAIL=1
  else
    say "PASS  ARRAY_N=${n}: rejected at elaboration by iverilog and yosys"
  fi
done

exit "${FAIL}"
