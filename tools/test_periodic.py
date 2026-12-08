#!/usr/bin/env python3
"""Tests for --periodic. Run: python3 -I -W error::DeprecationWarning tools/test_periodic.py
Renders size-32 cloths through the command line (every weave, 5 seeds) and checks what a truly
wrapped tile must satisfy. LOOMWORK_UNDER_TEST=path runs another copy of the generator (used to
prove the test fails when --periodic does nothing). Temporary files go under TMPDIR and are removed.

Why the property is mirror symmetry and not "first column differs from last column":
with --periodic the mirror axes are columns/rows 0 and size//2, so column size-1 must equal column 1
(the two sides of the axis), and column 0 is its own neighbour-less axis line. Column 0 and column
size-1 are neighbouring threads after the wrap; threads are at least 2 wide and the weave blocks at
least 4, so they often share a colour. That is fine, not a bug. Without --periodic the mirror axis lies
between columns, so column size-1 equals column 0 in EVERY row (a doubled line when tiled)."""
import os, subprocess, sys, tempfile, unittest
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GEN = os.environ.get("LOOMWORK_UNDER_TEST") or os.path.join(ROOT, "loomwork.py")
SIZE, SEEDS, WEAVES = 32, (1, 2, 3, 4, 5), ("twill", "basket", "mixed")


def render(path, seed, weave, *extra):
    r = subprocess.run([sys.executable, "-W", "error::DeprecationWarning", "-I", GEN, "--seed", str(seed),
                        "--size", str(SIZE), "--weave", weave, "--out", path, *extra],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    im = Image.open(path).convert("RGB")
    assert im.size == (SIZE, SIZE)
    return im.load()


class T(unittest.TestCase):
    def test_wrapped_symmetry(self):
        n = SIZE
        with tempfile.TemporaryDirectory(prefix="periodic_tmp") as d:
            out = os.path.join(d, "c.png")
            for weave in WEAVES:
                for seed in SEEDS:
                    px = render(out, seed, weave, "--periodic")
                    tag = "%s seed %d" % (weave, seed)
                    for y in range(n):
                        for x in range(n):
                            # mirror axis on line 0: line -x (wrapped) equals line x, both directions
                            self.assertEqual(px[x, y], px[(-x) % n, y], "column axis 0, " + tag)
                            self.assertEqual(px[y, x], px[y, (-x) % n], "row axis 0, " + tag)
                    for k in range(n // 2):
                        for y in range(n):
                            self.assertEqual(px[n // 2 - k, y], px[(n // 2 + k) % n, y], "axis n/2, " + tag)
                            self.assertEqual(px[y, n // 2 - k], px[y, (n // 2 + k) % n], "row axis n/2, " + tag)
                    # not a doubled line: the last column is NOT a copy of column 0 in every row
                    self.assertTrue(any(px[0, y] != px[n - 1, y] for y in range(n)), "doubled line, " + tag)
                    self.assertTrue(any(px[y, 0] != px[y, n - 1] for y in range(n)), "doubled row, " + tag)

    def test_default_is_doubled(self):
        """Control: without --periodic the first and last line are equal (documented), so the checks above can fail."""
        n = SIZE
        with tempfile.TemporaryDirectory(prefix="periodic_tmp") as d:
            out = os.path.join(d, "c.png")
            for weave in WEAVES:
                px = render(out, 3, weave)
                self.assertTrue(all(px[0, y] == px[n - 1, y] for y in range(n)), weave)


if __name__ == "__main__":
    unittest.main()
