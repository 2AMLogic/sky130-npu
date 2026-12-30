#!/usr/bin/env bash
# Exercise scratch setup from a caller that has its own synthesis request.
set -euo pipefail

here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
tmp="$(mktemp -d)"
trap 'rm -rf "${tmp}"' EXIT
smoke="${tmp}/flow/smoke"
mkdir -p "${smoke}" "${tmp}/caller"
cp "${here}"/{run.sh,counter.v,erc-spec.json} "${smoke}/"
cp "${here}/../pdk.json" "${tmp}/flow/"
# Bypass tool discovery and end the run at the first synthesis invocation.
cat > "${tmp}/flow/runner-lib.sh" <<'SH'
runner_parse_record() { :; }
runner_require_tools() { :; }
runner_check_pins() { PDK_VARIANT=test; }
klt() { exit 0; }
cd() {
  [[ "$1" != "${REFUSE_CD_TO:-}" ]] && builtin cd "$@"
}
SH

cd "${tmp}/caller"
original="${here}/../../rtl/synth/synth-request.json"
cp "${original}" synth-request.json
expect_setup_failure() {
  local status=0
  "${smoke}/run.sh" || status=$?
  cmp "${original}" synth-request.json
  [[ ${status} -ne 0 && ! -e synth.json ]]
}

touch "${tmp}/flow/build"  # a regular file prevents creation of build/smoke
expect_setup_failure
mv "${tmp}/flow/build" "${tmp}/blocker"
REFUSE_CD_TO="${tmp}/flow/build/smoke" expect_setup_failure

# With scratch available the same fixture must reach synthesis there.
"${smoke}/run.sh"
[[ -f "${tmp}/flow/build/smoke/synth.json" ]]
jq -e '.hdl_toplevel == "counter"' "${tmp}/flow/build/smoke/synth-request.json" >/dev/null
cmp "${original}" synth-request.json
