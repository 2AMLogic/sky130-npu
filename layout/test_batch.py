"""Exercise the batch CLI in a temporary checkout with local fleet and S3 shims."""

import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

BATCH = Path(__file__).with_name("batch.sh")


def write(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content)


def shim(path, body):
    write(path, "#!/bin/sh\nset -eu\n" + body + "\n")
    path.chmod(0o755)


class BatchCLI(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.repo = root / "repo"
        self.layout = self.repo / "layout"
        self.layout.mkdir(parents=True)
        shutil.copy2(BATCH, self.layout)
        self.record = self.layout / "records/trial"
        self.out = self.layout / "build/batch/trial"
        self.calls = root / "fleet-calls"
        self.calls.touch()

        tools = root / "bin"
        self.submitter = tools / "repo-script-submit.py"
        shim(self.submitter, """
case "$1" in
  --collect) exit "${COLLECT_RC:-0}" ;;
  *) echo 'unexpected submission' >&2; exit 99 ;;
esac""")
        shim(tools / "batch-fleet-provision.sh", """
case "$1" in
  status) exit 0 ;;
  launch)
    echo "$*" >> "$FLEET_CALLS"
    echo 'fleet launch'
    exit "${LAUNCH_RC:-0}"
    ;;
  *) exit 99 ;;
esac""")
        write(tools / "batch-fleet.env", 'BATCH_JOB_BUCKET="test-bucket"\n')
        self.aws = tools / "aws"
        shim(self.aws, 'echo "unexpected AWS call" >&2; exit 99')
        self.env = dict(os.environ, PATH=f"{tools}:{os.environ['PATH']}",
                        REPO_SCRIPT_SUBMIT=str(self.submitter), FLEET_CALLS=str(self.calls),
                        BATCH_SUBMIT_PROFILE="test-profile")

    def batch(self, *args, rc=0, **env):
        result = subprocess.run([self.layout / "batch.sh", *args], cwd=self.repo,
                                env={**self.env, **env}, text=True, capture_output=True, timeout=10)
        self.assertEqual(result.returncode, rc, result.stdout + result.stderr)
        return result

    def receipt(self):
        write(self.record / "batch-submit.json", json.dumps({
            "group": "rs-test", "jobs": ["rs-test-s00"], "image_profile": "heavylong"
        }))

    def test_collect_merges_nested_outputs_and_keeps_local_evidence(self):
        self.receipt()
        shard = self.out / "s00"
        remote = shard / "files/layout/records/trial"
        raw = shard / "files/layout/build/.klt/place-and-route/openroad-logs"
        write(self.record / "NOTES.md", "operator notes")
        write(self.record / "host-probe/result", "local probe")
        write(remote / "NOTES.md", "shard notes")
        write(remote / "host-probe/result", "shard probe")
        write(remote / "nested/par.json", "route report")
        write(raw / "stage/stdout.log", "router output")
        write(shard / "run.json", "run")
        write(shard / "harness.log", "harness")
        write(shard / "status.json", "status")
        write(self.out / "group.json", "group")

        self.batch("collect", "--record", "trial", "--allow-partial")
        self.batch("collect", "--record", "trial")
        for name, content in {
            "NOTES.md": "operator notes", "host-probe/result": "local probe",
            "nested/par.json": "route report", "openroad-logs/stage/stdout.log": "router output",
            "batch-run.json": "run", "batch-harness.log": "harness",
            "batch-status.json": "status", "batch-group.json": "group",
        }.items():
            self.assertEqual((self.record / name).read_text(), content, name)

    def test_collect_recovers_metadata_when_job_produced_no_outputs(self):
        self.receipt()
        write(self.out / "s00/harness.log", "job timed out")
        self.batch("collect", "--record", "trial", "--allow-partial", COLLECT_RC="1", rc=1)
        self.assertEqual((self.record / "batch-harness.log").read_text(), "job timed out")

    def refused_submission(self):
        self.receipt()
        write(self.record / "batch-submit.log",
              "[repo-script-submit] rs-test-s00: capacity wait exhausted after 600s\n")
        shim(self.aws, """
[ "$*" = "--profile test-profile s3api get-object --bucket test-bucket --key jobs/rs-test-s00/status.json /dev/null" ]
case "${AWS_RESULT:-NoSuchKey}" in
  present) exit 0 ;;
  offline) echo "Could not connect to the endpoint URL" >&2; exit 1 ;;
  *) echo "An error occurred (${AWS_RESULT:-NoSuchKey}) when calling the GetObject operation: test" >&2
     exit 254 ;;
esac""")

    def test_launch_requires_confirmed_missing_status_object(self):
        self.refused_submission()
        for status in ("ExpiredToken", "SlowDown", "AccessDenied", "NoSuchBucket", "offline", "present"):
            with self.subTest(status=status):
                self.batch("launch", "--record", "trial", rc=1, AWS_RESULT=status)
                self.assertEqual(self.calls.read_text(), "")

        self.batch("launch", "--record", "trial", AWS_RESULT="NoSuchKey")
        self.assertIn("--job rs-test-s00 ", self.calls.read_text())
        self.assertEqual(len(self.calls.read_text().splitlines()), 1)
        self.assertEqual((self.out / "launch.log").read_text(), "fleet launch\n")

    def test_only_capacity_refusals_can_be_retried(self):
        self.refused_submission()
        submit = self.record / "batch-submit.json"
        original = json.loads(submit.read_text())

        for outcome in (0, 1, 76, 77):
            with self.subTest(outcome=outcome):
                write(submit, json.dumps(original))
                self.calls.write_text("")
                self.batch("launch", "--record", "trial", LAUNCH_RC="75", rc=75)
                self.batch("launch", "--record", "trial", LAUNCH_RC=str(outcome), rc=outcome)
                # The inventory and S3 still show nothing. The local receipt
                # already says the second call did more than refuse capacity.
                history = submit.read_bytes()
                self.batch("launch", "--record", "trial", rc=1)
                self.assertEqual(submit.read_bytes(), history)
                self.assertEqual([r["exit_code"] for r in json.loads(history)["launches"]], [75, outcome])
                self.assertEqual(len(self.calls.read_text().splitlines()), 2)

    def test_interrupted_launch_remains_pending(self):
        self.refused_submission()
        submit = self.record / "batch-submit.json"
        # The fleet starts a call, but the calling shell never gets its exit
        # code. All subsequent inventory/status checks would still be empty.
        shim(self.submitter.with_name("batch-fleet-provision.sh"), """
case "$1" in
  status) exit 0 ;;
  launch) echo "$*" >> "$FLEET_CALLS"; kill -TERM "$PPID" ;;
esac""")
        self.batch("launch", "--record", "trial", rc=-15)
        pending = json.loads(submit.read_text())["launches"]
        self.assertEqual(len(pending), 1)
        self.assertIsNone(pending[0]["exit_code"])
        self.batch("launch", "--record", "trial", rc=1)
        self.assertEqual(len(self.calls.read_text().splitlines()), 1)

    def test_overlap_during_inventory_check_launches_once(self):
        self.refused_submission()
        shim(self.submitter.with_name("batch-fleet-provision.sh"), """
case "$1" in
  status)
    if [ -z "${NESTED:-}" ]; then
      if NESTED=1 ./layout/batch.sh launch --record trial; then exit 1; fi
    fi ;;
  launch) echo "$*" >> "$FLEET_CALLS" ;;
esac""")
        self.batch("launch", "--record", "trial")
        self.assertEqual(len(self.calls.read_text().splitlines()), 1)

    def git(self, *args):
        return subprocess.check_output(["git", "-c", "user.name=Test",
                                        "-c", "user.email=test@example.org", *args],
                                       cwd=self.repo, text=True).strip()

    def test_submit_rejects_record_in_archived_commit(self):
        self.git("init", "-q")
        self.receipt()
        self.git("add", ".")
        self.git("commit", "-qm", "record present")
        archive = self.git("rev-parse", "HEAD")
        self.git("rm", "-qr", "layout/records")
        self.git("commit", "-qm", "record absent")
        result = self.batch("submit", "--record", "trial", "--commit", archive, rc=2)
        self.assertIn("layout/records/trial", result.stderr)
        self.assertIn(archive, result.stderr)
        self.assertFalse(self.out.exists())

    def test_submit_uses_inputs_from_selected_commit(self):
        self.git("init", "-q")
        toolchain = self.repo / "flow/toolchain.json"
        write(toolchain, json.dumps({
            "batch": {"profile": "heavy", "openroad": "version-A", "timeout_s": 3600},
            "klayout_tools": {"pypi": "klayout-tools==1"},
        }))
        write(self.repo / "flow/pdk.json", '{"variant":"test-pdk"}')
        write(self.layout / "par-request.json", "{}\n")
        self.git("add", ".")
        self.git("commit", "-qm", "selected inputs")
        archive = self.git("rev-parse", "HEAD")
        write(toolchain, "{}")
        write(self.repo / "flow/pdk.json", "{}")
        write(self.layout / "par-request.json", '{"new":true}')
        self.git("commit", "-qam", "different inputs")

        shim(self.submitter, 'echo "group rs-test"; echo "  rs-test-s00"')
        self.batch("submit", "--record", "trial", "--commit", archive[:12])
        receipt = json.loads((self.record / "batch-submit.json").read_text())
        self.assertEqual(receipt["commit"], archive)
        self.assertEqual(receipt["request_sha256"], hashlib.sha256(b"{}\n").hexdigest())
        self.assertEqual(receipt["openroad"], "version-A")
        self.assertEqual(receipt["image_profile"], "heavy")
        self.assertEqual(receipt["job_timeout_s"], 3600)
        self.assertEqual(receipt["klt"], "klayout-tools==1")
        self.assertIn("--needs pdk:test-pdk", receipt["command"])
        self.assertIn("--output layout/records/trial "
                      "--output layout/build/.klt/place-and-route/openroad-logs",
                      receipt["command"])

    def test_record_argument_is_required(self):
        for command in ("submit", "launch", "collect"):
            with self.subTest(command=command):
                result = self.batch(command, rc=2, RECORD_ID="inherited")
                self.assertIn("--record ID is required", result.stderr)


if __name__ == "__main__":
    unittest.main()
