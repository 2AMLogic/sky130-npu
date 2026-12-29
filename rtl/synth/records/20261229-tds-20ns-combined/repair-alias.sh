#!/usr/bin/env bash
#
# rtl/synth/records/20261229-tds-20ns-combined/repair-alias.sh -- restore, in a copy of the
# preplacement_repair export, the two top-level aliases OpenROAD's flat
# write_verilog drops.
#
#   ./rtl/synth/records/20261229-tds-20ns-combined/repair-alias.sh [EXPORT [OUT]]
#
# EXPORT is the export as written (.v, or .v.gz); default: the archived
# combined/npu_top_preplacement.v.gz. OUT is the corrected netlist, always
# gzipped; default: the archived combined/npu_top_preplacement.aliasfix.v.gz.
# To reproduce, pass a fresh synthesis export and a scratch OUT. An export or
# result that differs from the recorded hash is an error, and OUT is replaced
# only by a completely written archive. OUT must be a file pathname: a
# directory, the input export and the archived export are refused.
#
# The defect, the two assigns and the checks are those of
# ../20261228-tds-20ns/repair-alias.sh (klayout-tools#11770): the flat export
# names the nets h_wdata / h_word while declaring input wb_dat_i, so 42 bits
# have no driver. undriven.py is that record's.
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
EXPORT="${1:-${HERE}/combined/npu_top_preplacement.v.gz}"
FIXED="${2:-${HERE}/combined/npu_top_preplacement.aliasfix.v.gz}"
WANT_EXPORT="399b093078031c234e3698213ee944ceaaa45b7d22a3344bfbe618bfa04194ee"
WANT="a95a320da72122340d08294aeb526b8454cd161870f8dd6f512fc14d0ed3130d"
[ -f "${EXPORT}" ] || { echo "error: ${EXPORT} not found" >&2; exit 2; }
# The record keeps the export as written; -ef also catches links and respellings.
[ ! -d "${FIXED}" ] || { echo "error: output ${FIXED} is a directory" >&2; exit 2; }
for KEEP in "${EXPORT}" "${HERE}/combined/npu_top_preplacement.v.gz"; do
  [ ! "${FIXED}" -ef "${KEEP}" ] || { echo "error: output ${FIXED} would overwrite the export ${KEEP}" >&2; exit 2; }
done

WORK="$(mktemp -d)"
PART=""
trap 'rm -rf "${WORK}"; [ -z "${PART}" ] || rm -f "${PART}"' EXIT
case "${EXPORT}" in
  *.gz) gzip -dc "${EXPORT}" > "${WORK}/export.v" ;;
  *) cp "${EXPORT}" "${WORK}/export.v" ;;
esac || { echo "error: could not read ${EXPORT}" >&2; exit 2; }
EXPORT_SHA="$(sha256sum "${WORK}/export.v" | cut -d' ' -f1)"
if [ "${EXPORT_SHA}" != "${WANT_EXPORT}" ]; then
  echo "error: export sha256 ${EXPORT_SHA} is not the one recorded (${WANT_EXPORT})" >&2
  exit 1
fi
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
if [ "${FIXED_SHA}" != "${WANT}" ]; then
  echo "error: result sha256 ${FIXED_SHA} is not the one recorded (${WANT})" >&2
  exit 1
fi
# Compress beside the destination and rename: a failed or partial write (a
# full disk) must leave an existing OUT as it was.
PART="$(mktemp "${FIXED}.XXXXXX")"
gzip -9n -c "${WORK}/aliasfix.v" > "${PART}" || { echo "error: compressing to ${FIXED} failed" >&2; exit 1; }
chmod 644 "${PART}"
mv -fT "${PART}" "${FIXED}"
PART=""
echo "export   sha256:${EXPORT_SHA}  (${EXPORT#"${HERE}/"})"
echo "aliasfix sha256:${FIXED_SHA}  (${FIXED#"${HERE}/"})"
