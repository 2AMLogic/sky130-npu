"""The harness finds the RTL through NPU_RTL_DIR / NPU_PDK_DIR, not fixed paths.

Runs ``rtl/check.sh`` with relocated common RTL and an independent bank wrapper.
The fixture can install either or both model depths, regardless of the models
present in the checkout's PDK.
"""

import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
CHECK = REPO / "rtl" / "check.sh"


@unittest.skipUnless(shutil.which("iverilog") and shutil.which("yosys"),
                     "needs iverilog and yosys on PATH")
class RelocatedLayout(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.common = self.tmp / "common RTL"
        self.seam = self.tmp / "elsewhere" / "bank seam"
        self.common.mkdir()
        self.seam.mkdir(parents=True)
        for f in (REPO / "rtl").glob("*.v"):
            shutil.copy(f, self.common)
        shutil.copy(Path(__file__).with_name("fixtures") / "npu_sram_bank.v", self.seam)
        self.model = self.install_model(1024)

    def install_model(self, depth):
        module = f"alternate_sram_{depth}"
        model = self.seam / "macro" / f"{depth} words" / f"{module}.v"
        model.parent.mkdir(parents=True)
        model.write_text(f"module {module}(input [$clog2({depth})-1:0] addr); endmodule\n")
        return model

    def run_check(self, rtl, pdk):
        env = {k: v for k, v in os.environ.items()
               if k not in ("NPU_RTL_DIR", "NPU_PDK_DIR")}
        env.update(NPU_RTL_DIR=str(rtl), NPU_PDK_DIR=str(pdk))
        return subprocess.run([str(CHECK), "4"], env=env, cwd=self.tmp,
                              capture_output=True, text=True)

    def test_relocated_absolute(self):
        r = self.run_check(self.common, self.seam)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("synthesis view (-DNPU_SRAM_MACRO over the macro) elaborates", r.stdout)

    def test_relocated_relative_resolves_against_repo_root(self):
        rel = Path(os.path.relpath(self.common, REPO)), Path(os.path.relpath(self.seam, REPO))
        r = self.run_check(*rel)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_missing_seam_fails(self):
        r = self.run_check(self.common, self.tmp / "nope")
        self.assertNotEqual(r.returncode, 0)

    def test_one_model_per_depth(self):
        self.install_model(512)
        r = self.run_check(self.common, self.seam)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        models = sorted(map(str, self.seam.glob("macro/*/*.v")))
        for depth in (1024, 512):
            r = subprocess.run(
                ["iverilog", "-g2012", "-DNPU_SRAM_MACRO", "-o", os.devnull,
                 f"-Pnpu_sram_bank.DEPTH_WORDS={depth}", "-s", "npu_sram_bank",
                 str(self.seam / "npu_sram_bank.v"), *models],
                capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_missing_required_module_fails(self):
        self.install_model(512)
        self.model.unlink()
        r = self.run_check(self.common, self.seam)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("FAIL  ARRAY_N=8: synthesis view", r.stdout)

    def test_missing_macro_model_fails(self):
        self.model.unlink()
        r = self.run_check(self.common, self.seam)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("PASS  ARRAY_N=4", r.stdout)
        self.assertIn("no SRAM Verilog model", r.stderr)

    def test_duplicate_module_fails(self):
        shutil.copy(self.model, self.model.with_name("other.v"))
        r = self.run_check(self.common, self.seam)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("already", r.stderr)
        self.assertIn("FAIL  ARRAY_N=8: synthesis view", r.stdout)


if __name__ == "__main__":
    unittest.main()
