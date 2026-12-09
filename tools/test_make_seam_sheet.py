#!/usr/bin/env python3
"""Test: make_seam_sheet.py --help exits 0 with usage; an unknown extension or an
unwritable output exits 2 with one stderr line and no traceback.
Run: python3 -I tools/test_make_seam_sheet.py   (scratch under TMPDIR if set, else cwd)"""
import os, subprocess, sys, tempfile, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOL = os.path.join(ROOT, "tools", "make_seam_sheet.py")


def run(*a):
    return subprocess.run([sys.executable, "-I", TOOL] + list(a), capture_output=True, text=True)


class T(unittest.TestCase):
    def test_help(self):
        for f in ("--help", "-h"):
            r = run(f)
            self.assertEqual(r.returncode, 0)
            self.assertIn("Usage:", r.stdout)
            self.assertEqual(r.stderr, "")

    def one_line(self, r):
        self.assertEqual(r.returncode, 2)
        self.assertEqual(len(r.stderr.strip().splitlines()), 1, r.stderr)
        self.assertNotIn("Traceback", r.stderr)

    def test_bad_ext(self):
        with tempfile.TemporaryDirectory(prefix="mss", dir=os.environ.get("TMPDIR") or os.getcwd()) as d:
            self.one_line(run(os.path.join(d, "x.nope")))

    def test_unwritable(self):
        with tempfile.TemporaryDirectory(prefix="mss", dir=os.environ.get("TMPDIR") or os.getcwd()) as d:
            self.one_line(run(os.path.join(d, "missing", "x.png")))


if __name__ == "__main__":
    unittest.main()
