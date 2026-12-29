#!/usr/bin/env bash
#
# rtl/synth/records/20261229-tds-20ns-combined/repair-alias.sh -- restore, in a copy of the
# preplacement_repair export, the two top-level aliases OpenROAD's flat
# write_verilog drops.
#
#   ./rtl/synth/records/20261229-tds-20ns-combined/repair-alias.sh
#
# The defect, the two assigns and the checks are those of
# ../20261228-tds-20ns/repair-alias.sh (klayout-tools#11770): the flat export
# names the nets h_wdata / h_word while declaring input wb_dat_i, so 42 bits
# have no driver. Only the paths and the expected hash differ. Reads
# combined/npu_top_preplacement.v.gz (the export as written) and writes
# combined/npu_top_preplacement.aliasfix.v.gz. undriven.py is that record's.
set -uo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
EXPORT="${HERE}/combined/npu_top_preplacement.v.gz"
FIXED="${HERE}/combined/npu_top_preplacement.aliasfix.v.gz"
WANT="${REPAIR_ALIAS_SHA256:-a95a320da72122340d08294aeb526b8454cd161870f8dd6f512fc14d0ed3130d}"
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

python3 -I "${HERE}/../20261228-tds-20ns/undriven.py" "${WORK}/aliasfix.v" || { echo "error: the result still has an undriven load bit" >&2; exit 1; }
FIXED_SHA="$(sha256sum "${WORK}/aliasfix.v" | cut -d' ' -f1)"
if [ -n "${WANT}" ] && [ "${FIXED_SHA}" != "${WANT}" ]; then
  echo "error: result sha256 ${FIXED_SHA} is not the one recorded (${WANT})" >&2
  exit 1
fi
gzip -9n -c "${WORK}/aliasfix.v" > "${FIXED}"
echo "export   sha256:${EXPORT_SHA}  (combined/npu_top_preplacement.v.gz)"
echo "aliasfix sha256:${FIXED_SHA}  (combined/npu_top_preplacement.aliasfix.v.gz)"
