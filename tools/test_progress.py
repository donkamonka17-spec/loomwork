#!/usr/bin/env python3
"""Test: check_tiling --progress writes only to stderr (one line per 50 combinations) and leaves stdout and the exit code unchanged.
Run: python3 -I tools/test_progress.py"""
import contextlib, io, os, sys, tempfile, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.argv = ["check_tiling.py"]
import check_tiling  # noqa: E402

check_tiling.SIZES, check_tiling.PALETTES, check_tiling.SEEDS = [8], ["indigo", "madder"], range(1, 26)  # 50 combinations


class T(unittest.TestCase):
    def go(self, progress):
        check_tiling.PROGRESS = progress
        out, err = io.StringIO(), io.StringIO()
        cwd = os.getcwd()
        with tempfile.TemporaryDirectory(prefix="progtest_") as d:
            os.chdir(d)
            try:
                with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                    rc = check_tiling.main()
            finally:
                os.chdir(cwd)
        return rc, out.getvalue(), err.getvalue()

    def test_progress(self):
        rc0, out0, err0 = self.go(False)
        rc1, out1, err1 = self.go(True)
        self.assertEqual((rc0, out0), (rc1, out1))
        self.assertEqual(err0, "")
        lines = err1.splitlines()
        self.assertEqual(len(lines), 1, err1)
        self.assertIn("50/50", lines[0])
        self.assertIn("elapsed", lines[0])
        self.assertIn("estimated", lines[0])


if __name__ == "__main__":
    unittest.main()
