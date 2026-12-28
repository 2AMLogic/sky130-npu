#!/usr/bin/env bash
#
# layout/run.sh -- place and route npu_top (ARRAY_N = 8, four OpenRAM 4 KB
# macros) from the committed gate-level netlist, single local typical corner.
#
#   ./layout/run.sh                 # run, scratch under layout/build/
#   ./layout/run.sh --record ID     # same, then copy request + envelope + routed
#                                   # GDS/DEF/netlist to layout/records/ID/ (append-only)
#
# Cold start: needs only the pinned klt (run through uvx, never a host
# install), openroad, jq and sky130A at the open_pdks commit in flow/pdk.json
# (PDK_ROOT). The pin checks and the record preamble are shared with the other
# flow runners in flow/runner-lib.sh. Inputs are staged into scratch as
# inputs/ so the committed par-request.json runs byte-for-byte unchanged:
#   inputs/npu_top_synth.v  <- the current synthesis record, resolved by
#                              rtl/synth/current-netlist.sh (never a record id here)
#   inputs/macro.lef        <- rtl/pdk/sky130/macro/.../*.lef (abstract, used for placement/routing)
#   inputs/macro.gds        <- the same directory's .gds.gz, gunzipped (merged into the stream)
# Single unit: one P&R run, no corner grid. It runs on a host lane from here,
# and on the Spot batch fleet through layout/run-batch.sh (FLOW_LANE=batch),
# which is where a route long enough to outlive a builder step belongs.
set -uo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${HERE}/.." && pwd)"
. "${REPO_ROOT}/flow/runner-lib.sh"

OUT="${HERE}/build"
MACRO_DIR="${REPO_ROOT}/rtl/pdk/sky130/macro/sky130_sram_4kbyte_1rw1r_32x1024_8"
MACRO=sky130_sram_4kbyte_1rw1r_32x1024_8

runner_parse_record "${HERE}/records" "$@"
runner_require_tools openroad gzip sha256sum

# Which netlist: rtl/synth/current-netlist.sh resolves the current synthesis
# record from rtl/synth/synth-request.json, so a new record moves this runner
# (and the gate-level consumers) at once instead of leaving a stale record id
# behind here. jq is checked by runner_require_tools above, so the ordering
# this resolve relies on still holds.
NETLIST_REL="$("${REPO_ROOT}/rtl/synth/current-netlist.sh" --relative)" || exit 2
NETLIST_SRC="${REPO_ROOT}/${NETLIST_REL}"

# The klt pin is flow/toolchain.json (layout needs klt >= 0.9.0 for
# macros[].halo and request.placement_density). The OpenROAD pin is the same
# file's `.openroad` on a host lane and `.batch.openroad` on the batch lane
# (FLOW_LANE=batch: the Spot heavy image, see layout/run-batch.sh).
runner_check_pins
OPENROAD_WANT="$(jq -er "$(runner_openroad_pin)" "${REPO_ROOT}/flow/toolchain.json")" || exit 2
OPENROAD_VERSION="$(openroad -version | sed 's/[[:space:]]*$//')" || exit 2
if [ "${OPENROAD_VERSION}" != "${OPENROAD_WANT}" ]; then
  echo "error: expected OpenROAD ${OPENROAD_WANT}, found '${OPENROAD_VERSION}'" >&2
  exit 2
fi

# Inputs must match the hashes reuse.lock.json pins for the macro views.
rm -rf "${OUT}"
mkdir -p "${OUT}/inputs"
cp "${NETLIST_SRC}" "${OUT}/inputs/npu_top_synth.v"
cp "${MACRO_DIR}/${MACRO}.lef" "${OUT}/inputs/macro.lef"
gzip -dc "${MACRO_DIR}/${MACRO}.gds.gz" > "${OUT}/inputs/macro.gds"
cp "${HERE}/par-request.json" "${OUT}/par-request.json"
cd "${OUT}"

# A host lane is a shared dispatch worker, so it runs OpenROAD on at most
# LAYOUT_HOST_THREADS threads (default 2) whatever the request says: the host
# lane is for short stages, and the request's own `threads` is the batch
# lane's. The response's stages[].threads records what ran.
THREAD_ARGS=()
[ "${FLOW_LANE:-local}" = "batch" ] || THREAD_ARGS=(--threads "${LAYOUT_HOST_THREADS:-2}")

echo "== klt place-and-route =="
klt place-and-route par-request.json --backend local --pdk "${PDK_VARIANT}" ${THREAD_ARGS[@]+"${THREAD_ARGS[@]}"} --format json > par.json 2> par.err
GDS="$(jq -r '.gds_path // empty' par.json 2>/dev/null)"
DEF="$(jq -r '.def_path // empty' par.json 2>/dev/null)"
VLOG="$(jq -r '.verilog_path // empty' par.json 2>/dev/null)"
[ "$(jq -r '.stage_reached' par.json 2>/dev/null)" = "route" ] && [ -f "${GDS}" ] && [ -f "${DEF}" ] && [ -f "${VLOG}" ] || fail "place-and-route"

{
  echo "openroad ${OPENROAD_VERSION}"
  echo "${KLT_VERSION}"
  echo "open_pdks ${PDK_WANT}"
  # Where it ran: nothing on a host lane; the batch lane names its fleet job.
  [ "${FLOW_LANE:-local}" != "batch" ] || echo "lane batch job ${EDA_JOB_ID:-unknown}"
  # Which synthesis record this run routed: a routed result is only as good as
  # the netlist behind it, so the record says which one that was.
  echo "netlist ${NETLIST_REL} sha256:$(sha256sum "${NETLIST_SRC}" | cut -d' ' -f1)"
} > tool-versions.txt
[ -f "${GDS}" ] && echo "routed gds sha256:$(sha256sum "${GDS}" | cut -d' ' -f1)" | tee -a tool-versions.txt

echo "== summary =="
jq -r '"pnr: \(.stage_reached) antenna=\(.antenna_violation_count) route_drc=\(.route_drc_violation_count)"' par.json 2>/dev/null

if [ -n "${RECORD_ID}" ]; then
  DEST="${HERE}/records/${RECORD_ID}"
  mkdir -p "${DEST}"
  # A failed run is recorded too (request, error, tool versions): a record
  # of "did not route, and why" is evidence, not clutter.
  scrub par.json > "${DEST}/par.json"
  scrub par.err > "${DEST}/par.err"
  cp par-request.json tool-versions.txt "${DEST}/"
  sha256sum par-request.json inputs/npu_top_synth.v inputs/macro.lef inputs/macro.gds \
    > "${DEST}/inputs.sha256" || fail "record input hashes"
  # Sourced evidence: route metrics, the raw GCell congestion report (when the
  # route stage ran) + openroad logs (counts come from these).
  for metric in .klt/place-and-route/*_route_metrics.json .klt/place-and-route/*_route_detour.metrics.json; do
    [ -f "${metric}" ] || continue
    cp "${metric}" "${DEST}/" || fail "record route metrics"
  done
  GRT_RPT="$(jq -r '.hdl_toplevel' par-request.json)_route_congestion.rpt"
  [ -f ".klt/place-and-route/${GRT_RPT}" ] \
    && scrub ".klt/place-and-route/${GRT_RPT}" > "${DEST}/${GRT_RPT}"
  for L in $(find .klt/place-and-route/openroad-logs -name stdout.log 2>/dev/null); do
    scrub "${L}" | gzip -9n > "${DEST}/openroad-$(basename "$(dirname "${L}")")-stdout.log.gz"
  done
  if [ "${FAIL}" = 0 ]; then
    gzip -9n -c "${GDS}" > "${DEST}/npu_top.gds.gz"
    gzip -9n -c "${DEF}" > "${DEST}/npu_top.def.gz"
    gzip -9n -c "${VLOG}" > "${DEST}/npu_top_routed.v.gz"
    klt env-provenance lint-envelope "${DEST}"/par.json || FAIL=1
  fi
  echo "recorded -> layout/records/${RECORD_ID}/"
fi
exit "${FAIL}"
