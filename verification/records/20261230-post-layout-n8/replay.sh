#!/usr/bin/env bash
# Usage: replay.sh PATH-PRINTED-BY-THE-ITEM-5-REPLAY
set -euo pipefail
record=$(cd "$(dirname "$0")" && pwd)
REPO_ROOT=$(git -C "$record" rev-parse --show-toplevel)
handoff=$(realpath "${1:?provide the extraction directory from item 5}")
source "$REPO_ROOT/flow/runner-lib.sh"
runner_require_tools openroad iverilog uvx sha256sum
runner_check_pins
cd "$REPO_ROOT"
version=$(openroad -version)
[[ ${version%% *} == "$(jq -er .openroad flow/toolchain.json)" ]] ||
    { echo "Unexpected OpenROAD version: $version" >&2; exit 1; }
iverilog_version=$(iverilog -V 2>/dev/null)
[[ ${iverilog_version%%$'\n'*} == "Icarus Verilog version $(jq -er .icarus flow/toolchain.json)" ]] ||
    { echo "Unexpected Icarus version: ${iverilog_version%%$'\n'*}" >&2; exit 1; }
flow_inputs=$REPO_ROOT/layout/sta/records/20261230-post-route-nom
(cd "$handoff" && sha256sum -c "$flow_inputs/inputs.sha256" "$flow_inputs/spef.sha256")
sha256sum -c "$record/simulation-inputs.sha256"
cell_library=$(jq -er .cell_library flow/pdk.json)
(cd "$PDK_ROOT_RESOLVED/$PDK_VARIANT/libs.ref/$cell_library/verilog" && sha256sum -c "$record/pdk-models.sha256")
# The relative paths in the three requests resolve from this depth.
out=$(mktemp -d "$REPO_ROOT/layout/sta/build/post-layout.XXXXXXXX")
echo "Writing SDF, requests, native reports and logs to $out"
cp "$handoff"/{macro.lef,macro_tt.lib,npu_top.spef,npu_top_routed.v} "$out/"
cp "$record"/{export,fv-ss_100C_1v60,fv-ff_n40C_1v95}.json "$out/"
klt sta "$out/export.json" --pdk "$PDK_VARIANT" --format json --work-dir "$out/export" \
    > "$out/export-report.json" 2> "$out/export.err"

# OpenSTA changes the DATE on every export. Compare every other byte to the
# original, then use the fresh, unmodified SDF for functional verification.
(
    cd "$out/export"
    for sdf in *.sdf; do
        digest=$(sed '/^ (DATE /d' "$sdf" | sha256sum | cut -d' ' -f1)
        printf '%s  %s\n' "$digest" "$sdf"
    done
) | diff -u "$record/sdf-timing.sha256" -
fv_spec=${PIN_PYPI/==/[functional-verification]==}
for corner in ss_100C_1v60 ff_n40C_1v95; do
    sdf="export/npu_top.def.$corner.sdf"
    digest=$(sha256sum "$out/$sdf" | cut -d' ' -f1)
    jq -e --arg corner "$corner" --arg hash "sha256:$digest" \
        '.status == "ok" and any(.corners[]; .corner == $corner and .sdf.content_hash == $hash)' \
        "$out/export-report.json" > /dev/null
    request="$out/fv-$corner.json"
    report="$out/report-$corner.json"
    if uvx --from "$fv_spec" klt functional-verification "$request" --format json \
        -o "$out/sim-$corner" > "$report" 2> "$out/sim-$corner.err"; then
        jq -e --arg digest "sha256:$digest" --slurpfile req "$request" '
            .status == "pass" and .environment.sdf.annotated and
            .environment.sdf.file.sha256 == $digest and
            ([.tests[] | select(.status == "passed") | .name] | sort) ==
            ($req[0].testbench.testcase | sort)
        ' "$report" > /dev/null || fail "$corner report is incomplete"
    else
        fail "$corner functional verification (stdout $report, stderr $out/sim-$corner.err, logs $out/sim-$corner/)"
    fi
done
exit "$FAIL"
