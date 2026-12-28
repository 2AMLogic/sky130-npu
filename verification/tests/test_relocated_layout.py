"""The harness finds the RTL through NPU_RTL_DIR / NPU_PDK_DIR, not fixed paths.

Copies the RTL into a layout that matches neither default (a ``common/``
directory and an unrelated, non-nested seam directory with a renamed SRAM
model), then runs ``rtl/check.sh`` against it.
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
        self.common = self.tmp / "common"
        self.seam = self.tmp / "elsewhere" / "seam"
        self.common.mkdir()
        self.seam.mkdir(parents=True)
        for f in (REPO / "rtl").glob("*.v"):
            shutil.copy(f, self.common)
        pdk = REPO / "rtl" / "pdk" / "sky130"
        source_model, = (pdk / "macro").glob("*/*.v")
        macro = "alternate_sram"
        self.model = self.seam / "macro" / macro / f"{macro}.v"
        self.model.parent.mkdir(parents=True)
        self.model.write_text(source_model.read_text().replace(source_model.stem, macro))
        wrapper = pdk / "npu_sram_bank.v"
        (self.seam / wrapper.name).write_text(
            wrapper.read_text().replace(source_model.stem, macro))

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

    def test_missing_macro_model_fails(self):
        self.model.unlink()
        r = self.run_check(self.common, self.seam)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("PASS  ARRAY_N=4", r.stdout)
        self.assertIn("expected exactly one SRAM Verilog model", r.stderr)

    def test_multiple_macro_models_fail(self):
        shutil.copy(self.model, self.model.with_name("other.v"))
        r = self.run_check(self.common, self.seam)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("expected exactly one SRAM Verilog model", r.stderr)


if __name__ == "__main__":
    unittest.main()
