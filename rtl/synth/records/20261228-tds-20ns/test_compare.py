"""Regression checks for the historical comparison's netlist binding."""

import contextlib
import io
import subprocess
import unittest
from pathlib import Path
from unittest.mock import patch

import compare


class HistoricalComparison(unittest.TestCase):
    def test_archived_comparison_reproduces(self):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            self.assertEqual(compare.main(), 0)
        self.assertEqual(output.getvalue(), (compare.HERE / "compare.md").read_text())

    def test_current_netlist_is_rejected_as_historical_baseline(self):
        # The current selector follows the latest synthesis record as main
        # moves. Substituting that netlist must invalidate the historical STA
        # envelope before any comparison rows are printed.
        current = Path(subprocess.check_output(
            [str(compare.REPO / "rtl/synth/current-netlist.sh")],
            text=True,
        ).strip())
        record, title, _ = compare.VARIANTS[0]
        substituted = ((record, title, current), *compare.VARIANTS[1:])
        output, errors = io.StringIO(), io.StringIO()
        with patch.object(compare, "VARIANTS", substituted), \
                contextlib.redirect_stdout(output), contextlib.redirect_stderr(errors):
            self.assertEqual(compare.main(), 1)
        self.assertEqual(output.getvalue(), "")
        self.assertIn(f"{record} timed sha256:", errors.getvalue())
        self.assertIn(str(current.relative_to(compare.REPO)), errors.getvalue())


if __name__ == "__main__":
    unittest.main()
