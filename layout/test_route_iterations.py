"""Check the detailed-route transcript against both archived router logs."""

from pathlib import Path
import re
import subprocess
import sys
import unittest

RECORD = Path(__file__).resolve().parent / "records" / "20261228-spot-macro-supply"
LOGS = (
    "openroad-a36c9c24868949e9bc7d8c5345ef8800-stdout.log.gz",
    "openroad-d0d9f0e4c82741358b93807ccdbfb283-stdout.log.gz",
)
FIRST_CALL_COUNTS = [
    81730, 62750, 59491, 12510, 2875, 1385, 999, 778, 616, 465, 191,
    91, 72, 21, 11, 11, 0,
]
SECOND_CALL_COUNTS = [
    93700, 74887, 72124, 62583, 59993, 59509, 59243, 59057, 58749,
    56323, 52816,
]


class RouteIterations(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.transcript = subprocess.check_output(
            [sys.executable, "route-iterations.py", *LOGS], cwd=RECORD, text=True
        )

    def test_iteration_counts_and_cutoffs(self):
        logs = self.transcript.split("== ")[1:]
        self.assertEqual(len(logs), len(LOGS))
        cutoffs = ((9, 90, 57866), (11, 40, 52816))
        for name, log, (iteration, percent, count) in zip(LOGS, logs, cutoffs):
            with self.subTest(log=name):
                self.assertTrue(log.startswith(name + "\n"))
                _, first, second = re.split(r"(?m)^detailed_route call \d+:\n", log)
                for call, totals in (
                    (first, FIRST_CALL_COUNTS),
                    (second, SECOND_CALL_COUNTS[:iteration]),
                ):
                    completed = re.findall(
                        r"(?m)^iteration (\d+):\n(?: +\d+%[^\n]*\n)*  violations (\d+)$",
                        call,
                    )
                    self.assertEqual(
                        [(int(number), int(total)) for number, total in completed],
                        list(enumerate(totals)),
                    )
                _, marker, partial = second.partition(f"iteration {iteration}:\n")
                self.assertTrue(marker, f"missing cutoff iteration {iteration}")
                last = partial.splitlines()
                self.assertRegex(last[-1], rf"^ +{percent}% +{count} violations ")

    def test_antenna_output_stays_out_of_route_calls(self):
        for marker in ("KLT_ANTENNA", "Antenna violations"):
            self.assertEqual(self.transcript.find(marker), -1, f"found {marker}")

    def test_committed_transcript_matches(self):
        self.assertTrue(
            self.transcript == (RECORD / "route-iterations.txt").read_text(),
            "regenerate route-iterations.txt with route-iterations.py and both route logs",
        )


if __name__ == "__main__":
    unittest.main()
