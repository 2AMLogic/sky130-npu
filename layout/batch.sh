#!/usr/bin/env bash
#
# layout/batch.sh -- run `layout/run.sh --record ID` on the Spot batch fleet,
# and collect what it wrote.
#
#   ./layout/batch.sh submit  --record ID [--issue N] [--timeout SECONDS] [--commit SHA]
#   ./layout/batch.sh launch  --record ID
#   ./layout/batch.sh collect --record ID [--wait SECONDS] [--allow-partial]
#
# Where it runs: 2am's `repo-script` job kind on the Spot heavy image
# (eda-batch-runner-heavy), on the profile flow/toolchain.json names at
# `.batch.profile` (heavylong: 32 vCPU and up to eight hours), so a route is
# cut off by neither a builder step's time limit nor the heavy profile's two
# hours. The image is not rebuilt for this repo:
#
#   klt        the same pin as every other lane (`.klayout_tools.pypi`),
#              installed into the job's venv with --pip
#   openroad   the image's own build, pinned at `.batch.openroad` and checked
#              by layout/run.sh before anything is staged
#   sky130A    the image's own PDK, checked against flow/pdk.json the same way
#
# Submitting needs 2am's repo-script-submit.py (REPO_SCRIPT_SUBMIT, default
# ~/GitHub/2am/infra/aws/repo-script-submit.py) and a submit identity. It
# archives one commit of this checkout, so the request and both runners must be
# committed first: a dirty tree is refused here, on the submit side, because
# the job can never see it. The capacity wait is the host rule's 600 s.
#
# The job's declared outputs are the record (what layout/run.sh writes last)
# and the OpenROAD stage logs (what klt writes throughout), so a run cut off
# by the job's timeout still comes back with every line OpenROAD printed.
#
# `submit` writes layout/records/ID/batch-submit.json (group, job id, commit,
# request digest) as soon as the shard is uploaded, so the next session collects
# instead of submitting the same run twice. A shard the 600 s capacity wait
# left NOT launched is already on S3: `launch` checks that it never started
# (the recorded refusal, the fleet inventory, its stored state; 2am#9957) and
# launches it again on the same job id, waiting another 600 s.
#
# `collect` reads the group back out of that file, waits up to --wait seconds
# (default 0: one read) and copies the shard's files into layout/records/ID/:
# the record layout/run.sh wrote on the instance, the raw stage logs when the
# record has none, and the fleet's own run.json and harness.log beside them.

set -uo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${HERE}/.." && pwd)"
TOOLCHAIN="${REPO_ROOT}/flow/toolchain.json"
RECORDS="${HERE}/records"
SUBMITTER="${REPO_SCRIPT_SUBMIT:-${HOME}/GitHub/2am/infra/aws/repo-script-submit.py}"

usage() {
  sed -n '/^# layout\/batch.sh/,/^set -uo/p' "${BASH_SOURCE[0]}" | sed -e 's/^# \{0,1\}//' -e '$d' >&2
  exit 2
}

record_id() {
  [[ "${1:-}" =~ ^[A-Za-z0-9][A-Za-z0-9_.-]*$ ]] || { echo "error: bad record id '${1:-}'" >&2; exit 2; }
  RECORD_ID="$1"
}

# The paths the job declares, in the order the submitter is given them.
outputs() {
  echo "layout/records/${RECORD_ID}"
  echo "layout/build/.klt/place-and-route/openroad-logs"
}

cmd_submit() {
  local issue="" timeout="" commit=""
  while [ $# -gt 0 ]; do
    case "$1" in
      --record) record_id "$2"; shift 2 ;;
      --issue) issue="$2"; shift 2 ;;
      --timeout) timeout="$2"; shift 2 ;;
      --commit) commit="$2"; shift 2 ;;
      *) echo "submit: unknown argument '$1'" >&2; usage ;;
    esac
  done
  [ -n "${RECORD_ID}" ] || { echo "submit: --record ID is required" >&2; usage; }
  [ ! -e "${RECORDS}/${RECORD_ID}" ] || { echo "record ${RECORD_ID} exists; records are append-only" >&2; exit 2; }
  [ -f "${SUBMITTER}" ] || { echo "error: repo-script-submit.py not at ${SUBMITTER}; set REPO_SCRIPT_SUBMIT" >&2; exit 2; }
  command -v aws >/dev/null || { echo "error: aws not on PATH" >&2; exit 2; }

  # The job archives a commit, so nothing uncommitted can reach it.
  [ -z "$(git -C "${REPO_ROOT}" status --porcelain)" ] || {
    echo "error: working tree is dirty; commit the request and runners first" >&2; exit 2; }
  local head
  head="$(git -C "${REPO_ROOT}" rev-parse HEAD)" || exit 2
  local sha="${commit:-${head}}"
  git -C "${REPO_ROOT}" cat-file -e "${sha}^{commit}" 2>/dev/null || { echo "error: no commit ${sha}" >&2; exit 2; }

  local profile klt
  profile="$(jq -er '.batch.profile' "${TOOLCHAIN}")" || exit 2
  klt="$(jq -er '.klayout_tools.pypi' "${TOOLCHAIN}")" || exit 2
  timeout="${timeout:-$(jq -er '.batch.timeout_s // 28800' "${TOOLCHAIN}")}" || exit 2

  local out="${HERE}/build/batch/${RECORD_ID}"
  rm -rf "${out}"; mkdir -p "${out}"
  local cmd=("${SUBMITTER}" --source-dir "${REPO_ROOT}" --commit "${sha}"
    --script layout/run-batch.sh --shard "--record ${RECORD_ID}"
    --image-profile "${profile}" --timeout "${timeout}"
    --pip "${klt}" --needs tool:openroad --needs "pdk:$(jq -er '.variant' "${REPO_ROOT}/flow/pdk.json")"
    --wait-for-capacity 600 --no-wait --out "${out}")
  local o
  for o in $(outputs); do cmd+=(--output "$o"); done
  [ -z "${issue}" ] || cmd+=(--issue "${issue}")

  echo "+ ${cmd[*]}"
  "${cmd[@]}" 2>&1 | tee "${out}/submit.log"
  local rc="${PIPESTATUS[0]}"

  # The submitter prints `group <id>` then one indented job id a shard.
  local group jobs
  group="$(sed -n 's/^group \(.*\)$/\1/p' "${out}/submit.log" | head -1)"
  jobs="$(sed -n 's/^  \(rs-[^ ]*\).*/\1/p' "${out}/submit.log" | tr '\n' ' ')"
  [ -n "${group}" ] || { echo "error: no group id in the submitter's output (exit ${rc}); see ${out}/submit.log" >&2; exit 1; }

  local dest="${RECORDS}/${RECORD_ID}"
  mkdir -p "${dest}"
  jq -n --arg record "${RECORD_ID}" --arg group "${group}" --arg jobs "${jobs% }" \
    --arg commit "${sha}" --arg profile "${profile}" --arg timeout "${timeout}" --arg klt "${klt}" \
    --arg openroad "$(jq -er '.batch.openroad' "${TOOLCHAIN}")" \
    --arg request_sha256 "$(sha256sum "${HERE}/par-request.json" | cut -d' ' -f1)" \
    --arg submitted_at "$(date -u +%Y-%m-%dT%H:%M:%SZ)" --arg exit_code "${rc}" \
    --arg command "${cmd[*]}" \
    '{schema: "sky130-npu.layout.batch-submit/1", record: $record, group: $group, jobs: ($jobs | split(" ")),
      commit: $commit, image_profile: $profile, job_timeout_s: ($timeout | tonumber),
      klt: $klt, openroad: $openroad, request_sha256: $request_sha256,
      submitted_at: $submitted_at, submit_exit_code: ($exit_code | tonumber), command: $command}' \
    > "${dest}/batch-submit.json" || exit 2
  cp "${out}/submit.log" "${dest}/batch-submit.log"
  echo "submitted -> layout/records/${RECORD_ID}/batch-submit.json (group ${group})"
  [ "${rc}" -eq 0 ] || echo "error: a shard did not launch (submitter exit ${rc}); see batch-submit.log, then: layout/batch.sh launch --record ${RECORD_ID}" >&2
  exit "${rc}"
}

# Launch a shard the submitter's capacity wait left NOT launched, on its own
# job id and already-uploaded inputs (2am#9957): `submit` stages and uploads
# first, so a shard refused for vCPU budget before create-fleet can be launched
# later without staging again. The launcher does not check whether the job is
# already running, so the three checks that say "unlaunched" are made here
# first and the launch is refused unless all three can be answered.
cmd_launch() {
  while [ $# -gt 0 ]; do
    case "$1" in
      --record) record_id "$2"; shift 2 ;;
      *) echo "launch: unknown argument '$1'" >&2; usage ;;
    esac
  done
  [ -n "${RECORD_ID}" ] || { echo "launch: --record ID is required" >&2; usage; }
  local submit="${RECORDS}/${RECORD_ID}/batch-submit.json"
  [ -f "${submit}" ] || { echo "error: ${submit} not found" >&2; exit 2; }
  local fleet="${SUBMITTER%/*}/batch-fleet-provision.sh" config="${SUBMITTER%/*}/batch-fleet.env"
  if [ ! -x "${fleet}" ] || [ ! -f "${config}" ]; then
    echo "error: ${fleet} or ${config} not found beside repo-script-submit.py" >&2; exit 2
  fi
  command -v aws >/dev/null || { echo "error: aws not on PATH" >&2; exit 2; }

  local group profile aws_profile job jobs
  group="$(jq -er '.group' "${submit}")" || exit 2
  profile="$(jq -er '.image_profile' "${submit}")" || exit 2
  aws_profile="${BATCH_SUBMIT_PROFILE:-batch-runner-submit}"
  read -r -a jobs <<< "$(jq -r '.jobs | join(" ")' "${submit}")" || exit 2
  [ "${#jobs[@]}" -eq 1 ] || { echo "error: expected one job in ${submit}, found ${#jobs[@]}" >&2; exit 2; }
  job="${jobs[0]}"
  local bucket
  bucket="$(sed -n 's/^BATCH_JOB_BUCKET="\(.*\)"$/\1/p' "${config}")"
  [ -n "${bucket}" ] || { echo "error: no BATCH_JOB_BUCKET in ${config}" >&2; exit 2; }

  # 1. The submission log names this shard's pre-launch capacity refusal.
  grep -q "\[repo-script-submit\] ${job}: capacity wait exhausted" "${RECORDS}/${RECORD_ID}/batch-submit.log" || {
    echo "refused: ${RECORD_ID}/batch-submit.log does not record a capacity refusal of ${job}; its launch outcome is unknown, so it is not retried" >&2; exit 1; }
  # 2. No instance in the fleet inventory carries the job id.
  local inventory
  inventory="$(timeout 300 "${fleet}" status --profile "${aws_profile}" 2>&1)" || { echo "refused: fleet status read failed" >&2; exit 1; }
  if grep -q "job=${job}" <<< "${inventory}"; then
    echo "refused: ${job} has an instance in the fleet inventory; let it run and collect" >&2; exit 1; fi
  # 3. No stored job state that says it started.
  local state
  state="$(aws --profile "${aws_profile}" s3 cp "s3://${bucket}/jobs/${job}/status.json" - 2>/dev/null | jq -r '.state // empty' 2>/dev/null)" || state=""
  case "${state}" in
    "") echo "checks: capacity refusal on record, no instance, no status record -- ${job} is unlaunched" ;;
    *) echo "refused: ${job} has status state '${state}'; leave a running shard alone and collect a terminal one" >&2; exit 1 ;;
  esac

  local cmd=("${fleet}" launch --config "${config}" --image-profile "${profile}" --job "${job}"
    --instances 1 --apply --profile "${aws_profile}" --wait-for-capacity 600)
  echo "+ ${cmd[*]}"
  "${cmd[@]}" 2>&1 | tee -a "${HERE}/build/batch/${RECORD_ID}/launch.log"
  local rc="${PIPESTATUS[0]}"
  local tmp
  tmp="$(jq --arg at "$(date -u +%Y-%m-%dT%H:%M:%SZ)" --arg exit "${rc}" \
    '.launches = ((.launches // []) + [{at: $at, exit_code: ($exit | tonumber)}])' "${submit}")" || exit 2
  printf '%s\n' "${tmp}" > "${submit}"
  [ "${rc}" -eq 0 ] || echo "error: launch of ${job} refused (exit ${rc}); retry with: layout/batch.sh launch --record ${RECORD_ID}" >&2
  exit "${rc}"
}

cmd_collect() {
  local wait=0 partial=""
  while [ $# -gt 0 ]; do
    case "$1" in
      --record) record_id "$2"; shift 2 ;;
      --wait) wait="$2"; shift 2 ;;
      --allow-partial) partial=1; shift ;;
      *) echo "collect: unknown argument '$1'" >&2; usage ;;
    esac
  done
  [ -n "${RECORD_ID}" ] || { echo "collect: --record ID is required" >&2; usage; }
  local submit="${RECORDS}/${RECORD_ID}/batch-submit.json"
  [ -f "${submit}" ] || { echo "error: ${submit} not found; was this record submitted from here?" >&2; exit 2; }
  [ -f "${SUBMITTER}" ] || { echo "error: repo-script-submit.py not at ${SUBMITTER}; set REPO_SCRIPT_SUBMIT" >&2; exit 2; }
  command -v aws >/dev/null || { echo "error: aws not on PATH" >&2; exit 2; }

  local group profile out
  group="$(jq -er '.group' "${submit}")" || exit 2
  profile="$(jq -er '.image_profile' "${submit}")" || exit 2
  out="${HERE}/build/batch/${RECORD_ID}"
  mkdir -p "${out}"

  local cmd=("${SUBMITTER}" --collect "${group}" --image-profile "${profile}" --wait "${wait}" --out "${out}")
  [ -z "${partial}" ] || cmd+=(--allow-partial)
  echo "+ ${cmd[*]}"
  "${cmd[@]}" 2>&1 | tee "${out}/collect.log"
  local rc="${PIPESTATUS[0]}"

  local dest="${RECORDS}/${RECORD_ID}" shard="" files="" raw=""
  for shard in "${out}"/s[0-9][0-9]; do
    [ -d "${shard}/files" ] || continue
    files="${shard}/files"
    # What layout/run.sh wrote on the instance, at its committed path.
    if [ -d "${files}/layout/records/${RECORD_ID}" ]; then
      cp -n "${files}/layout/records/${RECORD_ID}/." "${dest}/" || exit 2
    fi
    # The raw stage logs, when the record carries none: a run the job's
    # timeout cut off never reached layout/run.sh's own recording.
    raw="${files}/layout/build/.klt/place-and-route/openroad-logs"
    if [ -d "${raw}" ] && ! ls "${dest}"/*.log.gz >/dev/null 2>&1; then
      mkdir -p "${dest}/openroad-logs"
      cp -n "${raw}/." "${dest}/openroad-logs/" || exit 2
    fi
    [ ! -f "${shard}/run.json" ] || cp "${shard}/run.json" "${dest}/batch-run.json"
    [ ! -f "${shard}/harness.log" ] || cp "${shard}/harness.log" "${dest}/batch-harness.log"
    [ ! -f "${shard}/status.json" ] || cp "${shard}/status.json" "${dest}/batch-status.json"
  done
  cp "${out}/group.json" "${dest}/batch-group.json" 2>/dev/null
  echo "collected -> layout/records/${RECORD_ID}/ (collect exit ${rc})"
  exit "${rc}"
}

[ $# -gt 0 ] || usage
sub="$1"; shift
case "${sub}" in
  submit) cmd_submit "$@" ;;
  launch) cmd_launch "$@" ;;
  collect) cmd_collect "$@" ;;
  *) echo "unknown command '${sub}'" >&2; usage ;;
esac
