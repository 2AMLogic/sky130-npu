#!/usr/bin/env bash
# Re-extract the nominal interconnect on the item-2 route, then sweep both clocks.
set -euo pipefail
record=$(cd "$(dirname "$0")" && pwd)
REPO_ROOT=$(git -C "$record" rev-parse --show-toplevel)
source "$REPO_ROOT/flow/runner-lib.sh"
runner_require_tools openroad gzip sha256sum
runner_check_pins
version=$(openroad -version)
[[ ${version%% *} == "$(jq -r .openroad "$REPO_ROOT/flow/toolchain.json")" ]] ||
    { echo "Unexpected OpenROAD version: $version" >&2; exit 1; }

route="$REPO_ROOT/layout/records/20261229-spot-wide-west-channel"
macro=sky130_sram_4kbyte_1rw1r_32x1024_8
macro_dir="$REPO_ROOT/rtl/pdk/sky130/macro/$macro"
pdk="$PDK_ROOT_RESOLVED/$PDK_VARIANT"
cells="$pdk/libs.ref/sky130_fd_sc_hd"
scratch="$REPO_ROOT/layout/sta/build"
mkdir -p "$scratch"
out=$(mktemp -d "$scratch/post-route.XXXXXXXX")
echo "Writing extraction and STA to $out"
cd "$out"
gzip -dc "$route/npu_top.def.gz" > npu_top.def
gzip -dc "$route/npu_top_routed.v.gz" > npu_top_routed.v
cp "$macro_dir/$macro.lef" macro.lef
cp "$macro_dir/${macro}_TT_1p8V_25C.lib" macro_tt.lib
cp "$cells/techlef/sky130_fd_sc_hd__nom.tlef" nom.tlef
cp "$cells/lef/sky130_fd_sc_hd.lef" cells.lef
cp "$pdk/libs.tech/librelane/rules.openrcx.sky130A.nom.spef_extractor" nom.rules
sha256sum -c "$record/inputs.sha256"
cp "$record"/{extract.tcl,sta-20ns-request.json,sta-40ns-request.json} .
openroad -no_init -exit -threads 2 extract.tcl > extract.log 2>&1
# OpenRCX timestamps the header. Restore that one line from the recorded run,
# then verify every byte, including every net, against the original SPEF.
sed '/^\*DATE /c\*DATE "09:08:29 Wednesday December 30, 2026"' extracted.spef > npu_top.spef
sha256sum -c "$record/spef.sha256"

# The request reads the tracked compressed DEF directly so signoff can hash
# its actual input in a clean checkout. Mount the whole checkout on host lanes.
cd "$REPO_ROOT"
def_hash=$(sha256sum "$route/npu_top.def.gz" | cut -d' ' -f1)
spef_hash=$(cut -d' ' -f1 "$record/spef.sha256")
for period in 20 40; do
    request="$out/sta-${period}ns-request.json"
    report="$out/sta-${period}ns.json"
    klt sta "$request" --pdk "$PDK_VARIANT" --format json \
        --work-dir "$out/work-${period}ns" > "$report" 2> "$out/sta-${period}ns.err"
    jq -e --slurpfile request "$request" --arg geometry "sha256:$def_hash" \
        --arg spef "sha256:$spef_hash" '
        .status == "ok" and .geometry_source == "routed" and
        .provenance.input.content_hash == $geometry and .spef_content_hash == $spef and
        .clock_mode == "propagated" and .blackboxed_cells == [] and
        [.corners[].corner] == $request[0].pdk.corners and
        all(.corners[];
            .clock_propagation.clock_sinks > 0 and .spef_annotation.delay_changed and
            (.macro_liberties | length) == 1 and .timing_status == "constrained" and
            (.worst_slack_ns | type) == "number" and (.worst_hold_slack_ns | type) == "number")
    ' "$report" > /dev/null
done
