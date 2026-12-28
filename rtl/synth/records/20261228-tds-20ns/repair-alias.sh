#!/usr/bin/env bash
#
# rtl/synth/records/20261228-tds-20ns/repair-alias.sh -- restore, in a copy of the
# preplacement_repair export, the two top-level aliases OpenROAD's flat
# write_verilog drops.
#
#   ./rtl/synth/records/20261228-tds-20ns/repair-alias.sh
#
# The mapped netlist's npu_host passes the Wishbone write data and word address
# to the banks' hold-register write port with `assign h_wdata = wb_dat_i;` and
# `assign h_word = wb_adr_i[11:2];`. Flattened, the port bits and the passed
# nets are one net each, and write_verilog names that net h_wdata / h_word
# everywhere while the port declaration `input [31:0] wb_dat_i` still declares
# wb_dat_i: nothing in the written file joins them, so h_wdata and h_word
# (42 bits) have no driver and read x. undriven.py in this directory finds the
# 42 bits; the gate-level suite fails on them (record NOTES.md).
#
# Reads repair/npu_top_preplacement.v.gz (the export, as the tool wrote it, as
# committed) and writes repair/npu_top_preplacement.aliasfix.v.gz: the export
# byte for byte, with those two assigns added before the final endmodule and
# nothing else. Refuses a result that still has an undriven load bit, and a
# result whose uncompressed sha256 differs from the one this record timed
# (NOTES.md), unless REPAIR_ALIAS_SHA256 says otherwise. Prints both sha256s,
# of the uncompressed text. The export itself is left as the tool wrote it.
set -uo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
EXPORT="${HERE}/repair/npu_top_preplacement.v.gz"
FIXED="${HERE}/repair/npu_top_preplacement.aliasfix.v.gz"
WANT="${REPAIR_ALIAS_SHA256:-9cfcd7dfc560c2864f8cc06e7fc7c7d07ff126efe2898504abc94d661a6d347f}"
[ -f "${EXPORT}" ] || { echo "error: ${EXPORT} not found" >&2; exit 2; }

WORK="$(mktemp -d)"
trap 'rm -rf "${WORK}"' EXIT
gzip -dc "${EXPORT}" > "${WORK}/export.v"
EXPORT_SHA="$(sha256sum "${WORK}/export.v" | cut -d' ' -f1)"
[ "$(grep -c '^endmodule' "${WORK}/export.v")" = 1 ] || { echo "error: the export is not a single-module netlist" >&2; exit 2; }
grep -q 'assign h_wdata' "${WORK}/export.v" && { echo "error: the export already assigns h_wdata" >&2; exit 2; }

# Everything up to the last line (endmodule), then the aliases, then endmodule.
{
  sed '$d' "${WORK}/export.v"
  printf '\n  assign h_wdata = wb_dat_i;\n  assign h_word = wb_adr_i[11:2];\n'
  tail -1 "${WORK}/export.v"
} > "${WORK}/aliasfix.v"

python3 -I "${HERE}/undriven.py" "${WORK}/aliasfix.v" || { echo "error: the result still has an undriven load bit" >&2; exit 1; }
FIXED_SHA="$(sha256sum "${WORK}/aliasfix.v" | cut -d' ' -f1)"
if [ -n "${WANT}" ] && [ "${FIXED_SHA}" != "${WANT}" ]; then
  echo "error: result sha256 ${FIXED_SHA} is not the one recorded (${WANT})" >&2
  exit 1
fi
gzip -9n -c "${WORK}/aliasfix.v" > "${FIXED}"
echo "export   sha256:${EXPORT_SHA}  (repair/npu_top_preplacement.v.gz)"
echo "aliasfix sha256:${FIXED_SHA}  (repair/npu_top_preplacement.aliasfix.v.gz)"
