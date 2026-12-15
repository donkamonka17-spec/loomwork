#!/usr/bin/env python3
"""Test: check_tiling, svgcheck, palettecheck and selfcheck.sh must not use the system temp location. Run: python3 -I tools/test_tmpdir.py
Without TMPDIR its scratch dir goes in the current directory; with TMPDIR set, under TMPDIR.
tempfile.gettempdir is replaced by a tripwire, so any fall-back to the system temp location fails."""
import os, runpy, sys, tempfile, unittest
from pathlib import Path

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.argv = ["check_tiling.py"]
import check_tiling  # noqa: E402

check_tiling.SIZES, check_tiling.PALETTES, check_tiling.SEEDS = [8], ["indigo"], range(1, 3)


class T(unittest.TestCase):
    def setUp(self):
        self._d = tempfile.TemporaryDirectory(prefix="tmpdirtest_")
        self.d = os.path.realpath(self._d.name)
        self.cwd, self.env = os.getcwd(), os.environ.get("TMPDIR")
        self.gt, self.used, self.seen = tempfile.gettempdir, [], []
        tempfile.gettempdir = lambda: self.used.append(1) or self.gt()
        self._mk = tempfile.mkdtemp
        def mk(suffix=None, prefix=None, dir=None):
            r = self._mk(suffix, prefix, dir)
            self.seen.append(os.path.dirname(os.path.realpath(r)))
            return r
        tempfile.mkdtemp = mk
    def tearDown(self):
        tempfile.gettempdir, tempfile.mkdtemp = self.gt, self._mk
        os.chdir(self.cwd)
        if self.env is None: os.environ.pop("TMPDIR", None)
        else: os.environ["TMPDIR"] = self.env
        self._d.cleanup()

    def run_checker(self):
        os.chdir(self.d)
        self.assertEqual(check_tiling.main(), 0)

    def test_no_system_temp_without_tmpdir(self):
        os.environ.pop("TMPDIR", None)
        self.run_checker()
        self.assertEqual(self.used, [], "used the system temp location")
        self.assertEqual(self.seen, [self.d])
        self.assertEqual(os.listdir(self.d), [], "scratch dir not removed")

    def test_honours_tmpdir(self):
        t = os.path.join(self.d, "t"); os.mkdir(t)
        os.environ["TMPDIR"] = t
        self.run_checker()
        self.assertEqual(self.seen, [os.path.realpath(t)])

    def run_script(self, name, ok=True):
        """Run a shipped script in-process (cwd = scratch dir); returns its exit code."""
        os.chdir(self.d)
        path = os.path.join(ROOT, "tools", name)
        argv = sys.argv
        try:
            if name.endswith(".sh"):  # the python heredoc inside the shell script
                src = Path(path).read_text().split("<<'PY'\n", 1)[1].rsplit("\nPY", 1)[0]
                sys.argv = ["-", os.path.join(ROOT, "loomwork.py")]
                exec(compile(src, name, "exec"), {"__name__": "__main__"})
            else:
                sys.argv = [path]
                runpy.run_path(path, run_name="__main__")
        except SystemExit as e:
            return e.code
        finally:
            sys.argv = argv

    def script_cases(self, name):
        os.environ.pop("TMPDIR", None)
        code = self.run_script(name)
        self.assertEqual(self.used, [], name + " used the system temp location")
        self.assertEqual(self.seen, [self.d], name + " scratch dir not in cwd")
        self.assertEqual(os.listdir(self.d), [], name + " scratch dir not removed")
        return code

    def script_honours_tmpdir(self, name):
        t = os.path.join(self.d, "t"); os.mkdir(t)
        os.environ["TMPDIR"] = t
        self.run_script(name)
        self.assertEqual(self.seen, [os.path.realpath(t)])

    def test_svgcheck_cwd(self): self.assertEqual(self.script_cases("svgcheck.py"), 0)
    def test_svgcheck_tmpdir(self): self.script_honours_tmpdir("svgcheck.py")
    def test_palettecheck_cwd(self): self.assertEqual(self.script_cases("palettecheck.py"), 0)
    def test_palettecheck_tmpdir(self): self.script_honours_tmpdir("palettecheck.py")
    # selfcheck.sh needs its repo-root cwd for gallery files, so only the scratch location is checked
    def test_selfcheck_cwd(self): self.script_cases("selfcheck.sh")
    def test_selfcheck_tmpdir(self): self.script_honours_tmpdir("selfcheck.sh")

if __name__ == "__main__":
    unittest.main()
