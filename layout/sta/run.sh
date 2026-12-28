#!/usr/bin/env bash
#
# layout/sta/run.sh -- standalone pre-route STA read of npu_top from the
# committed gate-level netlist, at the three spec corners (tt, ss, ff) of the
# standard cells, at the clock period the request pins (20 ns: the 50 MHz
# target's cycle). The SRAM macro is held at its TT view at EVERY corner: the
# SS and FF macro views are not usable for signoff (reuse.lock.json), so only
# paths that touch no macro pin mean anything at ss and ff.
#
#   ./layout/sta/run.sh                 # run, scratch under layout/sta/build/
#   ./layout/sta/run.sh --record ID     # same, then copy report + probe + logs
#                                       # to layout/sta/records/ID/ (append-only)
#   ./layout/sta/run.sh --netlist PATH  # time that netlist instead of the
#                                       # current record's (a side measurement
#                                       # of a netlist nothing routes: the
#                                       # argument names a file, never a
#                                       # record id, and tool-versions.txt
#                                       # carries its path and sha256). With
#                                       # no --netlist, the runner resolves
#                                       # exactly the netlist it always did.
#
# Two sources, kept apart in the record:
#   1. `klt sta` in verilog (netlist) mode, `pdk.corners` -- one worst path per
#      corner and check type, labelled `netlist_estimate` by the tool.
#   2. `paths-probe.tcl`, a direct OpenROAD probe over the same decks, one run
#      per corner: macro / other slack split, and fanout, load and slew per net
#      on the controller and requantizer paths (klt sta has no through/from/to
#      selector and its path stages carry no fanout or load; see the record
#      NOTES.md). `breakdown.py` tabulates it into summary.md. Probe output is
#      labelled as such, never presented as `klt sta` output.
#
# Cold start: needs only the pinned klt (run through uvx, never a host
# install), openroad, jq, python3 and sky130A at the open_pdks commit in
# flow/pdk.json (PDK_ROOT). The pin checks and the record preamble are shared
# with the other flow runners in flow/runner-lib.sh. Inputs are staged into
# scratch as inputs/ so the committed sta-request.json runs byte-for-byte
# unchanged:
#   inputs/npu_top_synth.v  <- the current synthesis record, resolved by
#                              rtl/synth/current-netlist.sh (never a record id here),
#                              or the file --netlist named
#   inputs/macro.lef        <- rtl/pdk/sky130/macro/.../*.lef (abstract view)
#   inputs/macro_tt.lib     <- the same directory's TT Liberty, the view
#                              reuse.lock.json pins (OpenRAM analytical model)
# Three STA units, local, ideal clock, no wire-load model. Not post-route STA
# (#46), and no Fmax claim.
# Result is informational, not closure: CLAUDE.md "Throughput honesty".

set -uo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${HERE}/../.." && pwd)"
. "${REPO_ROOT}/flow/runner-lib.sh"

OUT="${HERE}/build"
MACRO_DIR="${REPO_ROOT}/rtl/pdk/sky130/macro/sky130_sram_4kbyte_1rw1r_32x1024_8"
MACRO=sky130_sram_4kbyte_1rw1r_32x1024_8
MACRO_LIB_TT="${MACRO}_TT_1p8V_25C.lib"   # the view reuse.lock.json pins (TT only; ss/ff is #153)

# `--netlist PATH` is taken out of the argument list here, in any position
# relative to `--record`; what is left goes to runner_parse_record unchanged.
NETLIST_ARG=""
RUN_ARGS=()
while [ $# -gt 0 ]; do
  case "$1" in
    --netlist) NETLIST_ARG="${2:?usage: run.sh [--netlist PATH] [--record ID]}"; shift 2 ;;
    *) RUN_ARGS+=("$1"); shift ;;
  esac
done
runner_parse_record "${HERE}/records" ${RUN_ARGS[@]+"${RUN_ARGS[@]}"}
runner_require_tools openroad sha256sum python3 gzip

# Which netlist: rtl/synth/current-netlist.sh resolves the current synthesis
# record from rtl/synth/synth-request.json, so a new record moves this runner
# at once instead of leaving a stale record id behind here. `--netlist PATH`
# times one named netlist instead, without touching that resolution: the
# file is recorded by path and sha256 in tool-versions.txt, so a record says
# which netlist was timed even when two sit in one synthesis record.
if [ -n "${NETLIST_ARG}" ]; then
  NETLIST_SRC="$(cd "$(dirname -- "${NETLIST_ARG}")" && pwd)/$(basename -- "${NETLIST_ARG}")" || exit 2
  [ -f "${NETLIST_SRC}" ] || { echo "error: --netlist ${NETLIST_ARG}: not a file" >&2; exit 2; }
  case "${NETLIST_SRC}" in
    "${REPO_ROOT}/"*) NETLIST_REL="${NETLIST_SRC#"${REPO_ROOT}/"}" ;;
    *) NETLIST_REL="${NETLIST_SRC}" ;;
  esac
else
  NETLIST_REL="$("${REPO_ROOT}/rtl/synth/current-netlist.sh" --relative)" || exit 2
  NETLIST_SRC="${REPO_ROOT}/${NETLIST_REL}"
fi

runner_check_pins

# Clock and corner come from the committed request, so the probe (and the
# std-cell deck lookup below) stay in sync with it -- one source, not two.
CLOCK_PORT="$(jq -r '.constraints.clock_port' "${HERE}/sta-request.json")"
CLOCK_PERIOD_NS="$(jq -r '.constraints.clock_period_ns' "${HERE}/sta-request.json")"
mapfile -t CORNERS < <(jq -r '.pdk.corners[]' "${HERE}/sta-request.json")
CELL_LIB="$(jq -r '.pdk.cell_library' "${HERE}/sta-request.json")"

# The decks the probe needs, resolved the same way the generated klt sta Tcl
# resolves them (checked, not assumed: a missing deck must stop the run here,
# not fail deep inside openroad).
STD_TLEF="${PDK_ROOT_RESOLVED}/${PDK_VARIANT}/libs.ref/${CELL_LIB}/techlef/${CELL_LIB}__nom.tlef"
STD_LEF="${PDK_ROOT_RESOLVED}/${PDK_VARIANT}/libs.ref/${CELL_LIB}/lef/${CELL_LIB}.lef"
std_lib() { echo "${PDK_ROOT_RESOLVED}/${PDK_VARIANT}/libs.ref/${CELL_LIB}/lib/${CELL_LIB}__$1.lib"; }
[ "${#CORNERS[@]}" -gt 0 ] || { echo "error: sta-request.json has no pdk.corners" >&2; exit 2; }
for F in "${STD_TLEF}" "${STD_LEF}" $(for C in "${CORNERS[@]}"; do std_lib "${C}"; done); do
  [ -f "${F}" ] || { echo "error: ${F} not found under the pinned PDK" >&2; exit 2; }
done

# The one macro Liberty any corner may load: the TT view reuse.lock.json pins.
# Checked before anything runs, so an SS / FF view can never stand in for it.
MACRO_LIB_PIN="$(jq -r --arg f "${MACRO_LIB_TT}" '.pins[].views // {} | to_entries[] | select(.key | endswith("/" + $f)) | .value.sha256' "${REPO_ROOT}/reuse.lock.json")"
[ "$(sha256sum "${MACRO_DIR}/${MACRO_LIB_TT}" | cut -d' ' -f1)" = "${MACRO_LIB_PIN}" ] \
  || { echo "error: ${MACRO_LIB_TT} does not match its reuse.lock.json sha256" >&2; exit 2; }
jq -e '[.macros[].lib[]] | all(. == "inputs/macro_tt.lib")' "${HERE}/sta-request.json" >/dev/null \
  || { echo "error: sta-request.json maps a corner to a macro Liberty other than inputs/macro_tt.lib" >&2; exit 2; }

# Inputs staged beside the request (a macros[] path that resolves outside the
# request's directory can fail under the sandboxed openroad), and the probe
# template instantiated with the deck paths -- openroad runs in a container
# whose wrapper mounts $PWD and $PDK_ROOT, so no environment crosses the
# boundary and the paths have to be written into the generated script.
rm -rf "${OUT}"
mkdir -p "${OUT}/inputs"
cp "${NETLIST_SRC}" "${OUT}/inputs/npu_top_synth.v"
cp "${MACRO_DIR}/${MACRO}.lef" "${OUT}/inputs/macro.lef"
cp "${MACRO_DIR}/${MACRO_LIB_TT}" "${OUT}/inputs/macro_tt.lib"
cp "${HERE}/sta-request.json" "${OUT}/sta-request.json"
for C in "${CORNERS[@]}"; do
  sed -e "s#@STA_STD_LIB@#$(std_lib "${C}")#" \
      -e "s#@STA_STD_TLEF@#${STD_TLEF}#" \
      -e "s#@STA_STD_LEF@#${STD_LEF}#" \
      -e "s#@STA_CLK_PERIOD@#${CLOCK_PERIOD_NS}#" \
      -e "s#@STA_CLK_PORT@#${CLOCK_PORT}#" \
      -e "s#@STA_CORNER@#${C}#" \
      "${HERE}/paths-probe.tcl" > "${OUT}/probe-${C}.tcl"
done
cd "${OUT}"

echo "== klt sta (pre-route, netlist mode) =="
klt sta sta-request.json --pdk "${PDK_VARIANT}" --format json > sta.json 2> sta.err
jq -e '.status' sta.json >/dev/null 2>&1 || fail "sta (no parseable response: $(tail -1 sta.err 2>/dev/null))"
[ "$(jq -r '.geometry_source' sta.json 2>/dev/null)" = "netlist_estimate" ] || fail "sta geometry_source is not netlist_estimate"
[ "sha256:$(sha256sum "${NETLIST_SRC}" | cut -d' ' -f1)" = "$(jq -r '.provenance.input.content_hash' sta.json 2>/dev/null)" ] || fail "sta report's netlist hash differs from the netlist current-netlist.sh resolved"

# The macro must have been TIMED, not blackboxed: request.macros[] with a lef
# but no lib is legal and still exits 0, timing the instance as an untimed
# blackbox -- a vacuous result that looks plausible. STA-0198 is OpenSTA's
# "creating black box" warning.
if grep -q 'STA-0198' .klt/sta/openroad-logs/*/stdout.log .klt/sta/openroad-logs/*/stderr.log 2>/dev/null; then
  fail "STA-0198 (black box) in the OpenROAD log: the macro was timed as an untimed blackbox; the timing is vacuous"
fi
# What each corner actually loaded, read back from the Tcl klt generated: its
# own std-cell deck plus the TT macro view, and nothing else; and the response's
# deck hash is that file's.
: > liberty-loaded.txt
for C in "${CORNERS[@]}"; do
  TCL=".klt/sta/sta_npu_top_synth__${C}.tcl"
  WANT="$(printf '%s\n%s' "$(std_lib "${C}")" "${OUT}/inputs/macro_tt.lib")"
  [ "$(awk '$1 == "read_liberty" {print $2}' "${TCL}")" = "${WANT}" ] || fail "${C}: generated Tcl does not load exactly the ${C} std-cell deck and the TT macro view"
  LIB_SHA="$(sha256sum "$(std_lib "${C}")" | cut -d' ' -f1)"
  [ "sha256:${LIB_SHA}" = "$(jq -r --arg c "${C}" '.corners[] | select(.corner == $c) | .deck.content_hash' sta.json)" ] || fail "${C}: sta deck hash does not match ${CELL_LIB}__${C}.lib"
  {
    echo "${C} std-cell ${CELL_LIB}__${C}.lib sha256:${LIB_SHA}"
    echo "${C} macro ${MACRO_LIB_TT} sha256:${MACRO_LIB_PIN}"
  } >> liberty-loaded.txt
done

echo "== probe (one OpenROAD run per corner) =="
for C in "${CORNERS[@]}"; do
  openroad -no_init -exit "probe-${C}.tcl" > "probe-${C}.txt" 2> "probe-${C}.err" || fail "${C}: probe exit=$?"
  grep -q 'PROBE macro instances found: 4' "probe-${C}.txt" || fail "${C}: probe: expected 4 macro instances"
  # The probe picks its path groups by the u_ctrl / u_array / u_rq hierarchy
  # prefixes, and a netlist that does not carry them (a flat export spells
  # them differently) leaves a group empty without any error: every figure
  # for that group would then describe some other path set.
  grep -Eq '^PROBE flip-flops: [1-9][0-9]*; u_ctrl [1-9][0-9]*, u_array [1-9][0-9]*, u_rq [1-9][0-9]*$' "probe-${C}.txt" \
    || fail "${C}: probe: an empty path group (u_ctrl / u_array / u_rq): the netlist's hierarchy does not match paths-probe.tcl"
  grep -q '^PROBE done' "probe-${C}.txt" || fail "${C}: probe did not finish"
done
# Also checks probe against klt sta (worst setup / hold per corner) and that
# every path's stage delays add up to its arrival.
python3 -I "${HERE}/breakdown.py" sta.json $(printf 'probe-%s.txt ' "${CORNERS[@]}") > summary.md \
  || fail "breakdown.py"

# Control against the first pre-route read (#154). Reported, not gated: a later
# netlist is expected to differ.
BASE="${HERE}/records/20261114-pre-route-tt-20ns/sta.json"
{
  echo "netlist sha256, this run:  $(jq -r '.provenance.input.content_hash' sta.json)"
  echo "netlist sha256, 20261114:  $(jq -r '.provenance.input.content_hash' "${BASE}")"
  echo "tt worst_slack_ns, this run: $(jq -r '.corners[] | select(.corner == "tt_025C_1v80") | .worst_slack_ns' sta.json)"
  echo "tt worst_slack_ns, 20261114: $(jq -r '.worst_slack_ns' "${BASE}")"
} > control.txt

echo "== summary =="
cat control.txt
jq -r '.corners[] | "sta \(.corner): worst_slack_ns=\(.worst_slack_ns) setup_violations=\(.setup_violation_count) worst_hold_slack_ns=\(.worst_hold_slack_ns) hold_violations=\(.hold_violation_count) path=\(.worst_setup_path.startpoint) -> \(.worst_setup_path.endpoint)"' sta.json
sed -n '/^## Slack split/,/^## Endpoints/p' summary.md

{
  echo "openroad $(openroad -version)"
  echo "klt ${KLT_VERSION}"
  echo "open_pdks ${PDK_WANT}"
  # What was timed: netlist, macro Liberty + LEF (the views reuse.lock.json
  # pins) and the std-cell decks, each with its sha256 -- a result through a
  # macro is only as good as the view behind it (spec section 7).
  echo "netlist ${NETLIST_REL} sha256:$(sha256sum "${NETLIST_SRC}" | cut -d' ' -f1)"
  echo "macro-lef rtl/pdk/sky130/macro/${MACRO}/${MACRO}.lef sha256:$(sha256sum "${MACRO_DIR}/${MACRO}.lef" | cut -d' ' -f1)"
  echo "liberty loaded per corner:"
  cat liberty-loaded.txt
} > tool-versions.txt

if [ -n "${RECORD_ID}" ]; then
  DEST="${HERE}/records/${RECORD_ID}"
  mkdir -p "${DEST}"
  # A failed run is recorded too (request, error, tool versions): a record
  # of "did not read, and why" is evidence, not clutter. scrub() keeps host
  # paths out; generated-sta.tcl (the Tcl klt generated for this run) is the
  # AC3b evidence that inputs/macro_tt.lib was read_liberty'd.
  scrub sta.json > "${DEST}/sta.json"
  scrub sta.err > "${DEST}/sta.err"
  cp summary.md control.txt "${DEST}/" || fail "record copy"
  for C in "${CORNERS[@]}"; do
    scrub "probe-${C}.txt" > "${DEST}/probe-${C}.txt"
    scrub "probe-${C}.err" > "${DEST}/probe-${C}.err"
    scrub ".klt/sta/sta_npu_top_synth__${C}.tcl" > "${DEST}/generated-sta-${C}.tcl"
  done
  cp "${HERE}/paths-probe.tcl" sta-request.json tool-versions.txt "${DEST}/" || fail "record copy"
  # One log pair per corner; invocation.json names the corner's script.
  for D in .klt/sta/openroad-logs/*/; do
    C="$(grep -o 'sta_npu_top_synth__[A-Za-z0-9_]*\.tcl' "${D}invocation.json" | head -1 | sed 's/.*__//; s/\.tcl$//')"
    for L in stdout stderr; do
      scrub "${D}${L}.log" | gzip -9n > "${DEST}/openroad-klt-sta-${C}-${L}.log.gz"
    done
  done
  klt env-provenance lint-envelope "${DEST}"/sta.json || FAIL=1
  echo "recorded -> layout/sta/records/${RECORD_ID}/"
fi
exit "${FAIL}"
