#!/usr/bin/env python3
"""Test: two output names that reach the same file through a symlinked folder are refused (exit 2,
nothing written); empty --out / --preview give a clear message. Run: python3 -I tools/test_symlink_collision.py
Symlinks are made at run time under TMPDIR (else the current directory); skipped if unsupported."""
import os, subprocess, sys, tempfile, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GEN = os.path.join(ROOT, "loomwork.py")


def run(*args, cwd):
    return subprocess.run([sys.executable, "-I", GEN, "--size", "16", *args],
                          capture_output=True, text=True, cwd=cwd)


class T(unittest.TestCase):
    def setUp(self):
        self._d = tempfile.TemporaryDirectory(prefix="symcoll_", dir=os.environ.get("TMPDIR") or os.getcwd())
        self.d = os.path.realpath(self._d.name)
        os.mkdir(os.path.join(self.d, "real"))
        try:
            os.symlink("real", os.path.join(self.d, "lnk"), target_is_directory=True)
        except (OSError, NotImplementedError, AttributeError):
            self._d.cleanup()
            self.skipTest("symlinks not supported")

    def tearDown(self):
        self._d.cleanup()

    def refused(self, *args):
        r = run(*args, cwd=self.d)
        self.assertEqual(r.returncode, 2, r.stderr)
        self.assertIn("must be different files", r.stderr)
        self.assertEqual(os.listdir(os.path.join(self.d, "real")), [])

    def test_out_vs_each_map(self):
        for flag in ("--normal", "--preview", "--height", "--orm", "--roughness", "--ao"):
            with self.subTest(flag=flag):
                self.refused("--out", "lnk/x.png", flag, "real/x.png")
                self.refused("--out", "real/x.png", flag, "lnk/x.png")

    def test_map_vs_map(self):
        self.refused("--out", "o.png", "--normal", "lnk/m.png", "--height", "real/m.png")

    def test_dotdot_and_relative(self):
        self.refused("--out", "lnk/x.png", "--normal", os.path.join("real", os.pardir, "lnk", "x.png"))

    def test_palette_from(self):
        img = os.path.join(self.d, "real", "src.png")
        r = run("--out", img, cwd=self.d)
        self.assertEqual(r.returncode, 0, r.stderr)
        r = run("--palette-from", "lnk/src.png", "--out", "real/src.png", cwd=self.d)
        self.assertEqual(r.returncode, 2)
        self.assertIn("--palette-from and --out must be different files", r.stderr)

    def test_different_files_still_work(self):
        r = run("--out", "lnk/a.png", "--normal", "real/b.png", "--preview", "c.png", cwd=self.d)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(sorted(os.listdir(os.path.join(self.d, "real"))), ["a.png", "b.png"])

    def test_empty_names(self):
        r = run("--out", "", cwd=self.d)
        self.assertEqual(r.returncode, 2)
        self.assertIn("--out needs a file name", r.stderr)
        r = run("--out", "o.png", "--preview", "", cwd=self.d)
        self.assertEqual(r.returncode, 2)
        self.assertIn("--preview needs a file name", r.stderr)
        self.assertFalse(os.path.exists(os.path.join(self.d, "o.png")))


if __name__ == "__main__":
    unittest.main()
