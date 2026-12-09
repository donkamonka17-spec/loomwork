#!/usr/bin/env python3
"""Test: check_tiling 'generator not found' prints the name as given (no absolute path) and exits 1.
Run: python3 -I tools/test_genpath.py"""
import os, subprocess, sys, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class T(unittest.TestCase):
    def test_name_as_given(self):
        r = subprocess.run([sys.executable, "-I", os.path.join(ROOT, "tools", "check_tiling.py"), "no_such_dir/nope.py"],
                           capture_output=True, text=True, cwd=ROOT)
        self.assertEqual(r.returncode, 1)
        self.assertEqual(r.stderr.strip(), "generator not found: no_such_dir/nope.py")
        self.assertNotIn(ROOT, r.stderr)


if __name__ == "__main__":
    unittest.main()
