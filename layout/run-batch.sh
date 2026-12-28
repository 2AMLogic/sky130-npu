#!/usr/bin/env bash
#
# layout/run-batch.sh -- layout/run.sh on the Spot batch fleet's heavy image.
#
#   ./layout/run-batch.sh --record ID
#
# Submitted by layout/batch.sh (2am's `repo-script` job kind); never run by
# hand on a dispatch worker. Same runner, same record, one difference in what
# it trusts: FLOW_LANE=batch tells flow/runner-lib.sh that the klt on PATH is
# the pin (the job's venv installed it from flow/toolchain.json) and that the
# OpenROAD to check is the image's (`.batch.openroad`), not the host lane's
# docker build. Both checks still fail closed before anything is staged.
#
# A fleet job collects only its declared outputs, not a script's console, so
# when layout/run.sh stops before it records anything (a pin check, a missing
# tool) its console is written into the record directory instead, where
# layout/batch.sh collect finds it.

set -uo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
export FLOW_LANE=batch

console="$(mktemp)"
"${HERE}/run.sh" "$@" 2>&1 | tee "${console}"
rc="${PIPESTATUS[0]}"
if [ "${rc}" -ne 0 ] && [ "$#" -eq 2 ] && [ "$1" = "--record" ] && [ ! -d "${HERE}/records/$2" ]; then
  mkdir -p "${HERE}/records/$2"
  { echo "layout/run.sh exited ${rc} before recording; its console follows"
    echo "EDA_JOB_ID=${EDA_JOB_ID:-unset}"
    cat "${console}"; } > "${HERE}/records/$2/batch-console.txt"
fi
rm -f "${console}"
exit "${rc}"
