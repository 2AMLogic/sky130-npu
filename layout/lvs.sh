#!/usr/bin/env bash
#
# layout/lvs.sh -- klt lvs of the committed routed npu_top stream against the
# committed post-route netlist (T1 item 4, #45).
#
#   ./layout/lvs.sh stub               # rewrite lvs/sram-pins.spice from the SRAM LEF
#   ./layout/lvs.sh run --record ID    # compare + negative control -> records/ID/
#   ./layout/lvs.sh submit --record ID # the same, on the Spot batch fleet
#   ./layout/lvs.sh collect --record ID [--wait SECONDS]
#   ./layout/lvs.sh check --record ID  # klt lvs --check on the committed report
#
# `run` extracts a 113 MB stream: use `submit` from a dispatch worker. The
# fleet's `klt-lvs` job kind is not used because its image carries an older klt
# than flow/toolchain.json pins; `submit` is 2am's `repo-script` job kind, which
# installs the pin, as layout/batch.sh does for routing.
#
# `run` compares twice. The second compare is the negative control: the macro
# supply expectations are swapped, so it must report all four SRAM instances on
# both pins. That shows the first compare's clean power verdict graded them.
#
# The klt and open_pdks pin checks are flow/runner-lib.sh's. Records are
# append-only.

set -uo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${HERE}/.." && pwd)"
. "${REPO_ROOT}/flow/runner-lib.sh"

ROUTE=layout/records/20261229-spot-wide-west-channel
GDS="${ROUTE}/npu_top.gds.gz"
NETLIST_GZ="${ROUTE}/npu_top_routed.v.gz"
NETLIST=layout/lvs/inputs/npu_top_routed.v
MACRO=sky130_sram_4kbyte_1rw1r_32x1024_8
STUB=layout/lvs/sram-pins.spice
SUBMITTER="${REPO_SCRIPT_SUBMIT:-${HOME}/GitHub/2am/infra/aws/repo-script-submit.py}"

usage() {
  sed -n '/^# layout\/lvs.sh/,/^set -uo/p' "${BASH_SOURCE[0]}" | sed -e 's/^# \{0,1\}//' -e '$d' >&2
  exit 2
}

write_stub() {
  { echo "* Pin-order stub for ${MACRO}, for klt lvs reference.pin_order_files."
    echo "* The PIN names of the committed LEF, in LEF order. Pins only, no devices."
    echo "* Regenerate with ./layout/lvs.sh stub."
    echo ".subckt ${MACRO}"
    awk '$1 == "PIN" { print $2 }' "${REPO_ROOT}/rtl/pdk/sky130/macro/${MACRO}/${MACRO}.lef" |
      paste -d' ' - - - - - - - - | sed -e 's/ *$//' -e 's/^/+ /'
    echo ".ends ${MACRO}"
  }
}

unpack_reference() {
  mkdir -p "${REPO_ROOT}/layout/lvs/inputs"
  gzip -dc "${REPO_ROOT}/${NETLIST_GZ}" > "${REPO_ROOT}/${NETLIST}" || exit 2
}

cmd_run() {
  local records="${HERE}/records"
  # batch-run has already refused an existing id and opened the directory.
  [ "${LVS_RECORD_OPEN:-}" != 1 ] || records="${HERE}/build/none"
  runner_parse_record "${records}" "$@"
  [ -n "${RECORD_ID}" ] || usage
  runner_require_tools gzip git cmp
  runner_check_pins
  export PDK="${PDK_VARIANT}"
  cmp -s <(write_stub) "${REPO_ROOT}/${STUB}" || { echo "error: ${STUB} does not match the LEF; run ./layout/lvs.sh stub" >&2; exit 2; }
  unpack_reference

  # Compare in a tree of its own that mirrors the repository's paths: klt
  # records them relative to the git checkout it finds (a fleet job's source
  # archive is not one), so the report verifies from the repository root.
  local stage="${HERE}/build/lvs-stage" dest="${HERE}/records/${RECORD_ID}" f
  rm -rf "${stage}"
  for f in "${GDS}" "${NETLIST}" "${STUB}" layout/lvs/request.json; do
    mkdir -p "${stage}/$(dirname "$f")"
    cp "${REPO_ROOT}/$f" "${stage}/$f" || exit 2
  done
  jq '.options.power_connectivity.expected_nets |= (.vccd1 = "VSS" | .vssd1 = "VDD")' \
    "${stage}/layout/lvs/request.json" > "${stage}/layout/lvs/request-control.json" || exit 2
  git -C "${stage}" init -q && git -C "${stage}" add -A -f || exit 2

  mkdir -p "${dest}"
  cp "${stage}/layout/lvs/request.json" "${dest}/lvs-request.json"
  ( cd "${REPO_ROOT}" && sha256sum "${GDS}" "${NETLIST_GZ}" "${NETLIST}" "${STUB}" ) > "${dest}/inputs.sha256" || fail "input hashes"
  { echo "klt ${KLT_VERSION#klt }"
    echo "open_pdks ${PDK_WANT}"
    echo "EDA_JOB_ID ${EDA_JOB_ID:-local}"
    echo "gds (uncompressed) sha256:$(gzip -dc "${REPO_ROOT}/${GDS}" | sha256sum | cut -d' ' -f1)"
  } > "${dest}/tool-versions.txt"

  # The two compares are independent, so they run side by side.
  echo "== klt lvs, and its negative control =="
  ( cd "${stage}" && klt lvs layout/lvs/request-control.json --omit-mismatches --format json -o control.full.json > /dev/null 2> control.err ) &
  local control_pid=$!
  ( cd "${stage}" && klt lvs layout/lvs/request.json --progress --format json -o "${dest}/lvs.json" > /dev/null )
  local rc=$?
  echo "$(date -u +%FT%TZ) compare finished, exit ${rc}"
  [ "${rc}" -eq 0 ] || fail "klt lvs exit ${rc}"
  wait "${control_pid}"
  rc=$?
  cat "${stage}/control.err" >&2
  jq '{note: "negative control: vccd1/vssd1 expectations swapped; only these fields are kept",
       status, power_connectivity, klt_version: .provenance.klt_version,
       input: .provenance.input}' "${stage}/control.full.json" > "${dest}/control.json" || fail "control exit ${rc}"

  jq -e '.status == "match" and .error_count == 0
         and (.power_connectivity | .status == "match" and .finding_count == 0
              and .unchecked_expected_pins == [] and .excluded_pins == []
              and ([.power_pins[] | ascii_downcase] | contains(["vccd1","vssd1","vgnd","vpwr","vpb"])))' \
    "${dest}/lvs.json" >/dev/null || fail "lvs gate"
  jq -e '[.power_connectivity.findings[] | {pin: (.pin | ascii_downcase), n: .instance_count}]
         | sort_by(.pin) == [{pin: "vccd1", n: 4}, {pin: "vssd1", n: 4}]' \
    "${dest}/control.json" >/dev/null || fail "control did not report the four SRAM instances on both pins"

  klt env-provenance lint-envelope "${dest}/lvs.json" "${dest}/control.json" || fail "lint-envelope"
  jq '{status, error_count, category_counts, power: (.power_connectivity | {status, power_pins, instance_count, finding_count})}' "${dest}/lvs.json"
  echo "recorded -> layout/records/${RECORD_ID}/"
  exit "${FAIL}"
}

# On the fleet a job collects only its declared outputs, so the console is
# written straight into the record directory: a run the job's timeout cuts off
# still returns klt's progress lines. The record directory therefore exists
# before `run` starts, which is told so by LVS_RECORD_OPEN.
cmd_batch_run() {
  local id="${2:?usage: lvs.sh batch-run --record ID}"
  [ ! -e "${HERE}/records/${id}" ] || { echo "record ${id} exists; records are append-only" >&2; exit 2; }
  mkdir -p "${HERE}/records/${id}"
  FLOW_LANE=batch LVS_RECORD_OPEN=1 "${BASH_SOURCE[0]}" run --record "${id}" 2>&1 |
    tee "${HERE}/records/${id}/batch-console.txt"
  exit "${PIPESTATUS[0]}"
}

cmd_submit() {
  runner_parse_record "${HERE}/records" "$@"
  [ -n "${RECORD_ID}" ] || usage
  [ -z "$(git -C "${REPO_ROOT}" status --porcelain)" ] || { echo "error: working tree is dirty; commit first" >&2; exit 2; }
  local out="${HERE}/build/batch/${RECORD_ID}"
  rm -rf "${out}"; mkdir -p "${out}"
  "${SUBMITTER}" --source-dir "${REPO_ROOT}" --script layout/lvs.sh \
    --shard "batch-run --record ${RECORD_ID}" --image-profile heavylong --timeout 28800 \
    --pip "$(jq -r '.klayout_tools.pypi' "${REPO_ROOT}/flow/toolchain.json")" \
    --needs "pdk:$(jq -r '.variant' "${REPO_ROOT}/flow/pdk.json")" \
    --output "layout/records/${RECORD_ID}" --issue 45 \
    --wait-for-capacity 600 --no-wait --out "${out}" 2>&1 | tee "${out}/submit.log"
  exit "${PIPESTATUS[0]}"
}

cmd_collect() {
  [ "${1:-}" = "--record" ] || usage
  local id="${2:?}" wait=0
  [ "${3:-}" != "--wait" ] || wait="${4:?}"
  local out="${HERE}/build/batch/${id}" dest="${HERE}/records/${id}" group name
  group="$(sed -n 's/^group \(.*\)$/\1/p' "${out}/submit.log" | head -1)"
  [ -n "${group}" ] || { echo "error: no group id in ${out}/submit.log" >&2; exit 2; }
  "${SUBMITTER}" --collect "${group}" --image-profile heavylong --wait "${wait}" --out "${out}"
  local rc=$?
  if [ -d "${out}/s00/files/layout/records/${id}" ]; then
    mkdir -p "${dest}"
    cp -Rn "${out}/s00/files/layout/records/${id}/." "${dest}/" || exit 2
    cp "${out}/submit.log" "${dest}/batch-submit.log"
    for name in run.json status.json; do
      [ ! -f "${out}/s00/${name}" ] || cp "${out}/s00/${name}" "${dest}/batch-${name}"
    done
  fi
  exit "${rc}"
}

cmd_check() {
  [ "${1:-}" = "--record" ] || usage
  local id="${2:?}"
  runner_require_tools gzip
  runner_check_pins
  export PDK="${PDK_VARIANT}"
  unpack_reference
  cd "${REPO_ROOT}" || exit 2
  sha256sum -c "layout/records/${id}/inputs.sha256" || exit 3
  klt lvs --check "layout/records/${id}/lvs.json" --format json
}

[ $# -gt 0 ] || usage
sub="$1"; shift
case "${sub}" in
  stub) write_stub > "${REPO_ROOT}/${STUB}" ;;
  run) cmd_run "$@" ;;
  batch-run) cmd_batch_run "$@" ;;
  submit) cmd_submit "$@" ;;
  collect) cmd_collect "$@" ;;
  check) cmd_check "$@" ;;
  *) usage ;;
esac
