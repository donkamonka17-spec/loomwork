#!/usr/bin/env python3
"""Tests for --normal / --strength. Run: python3 -W error::DeprecationWarning -I tools/test_normal.py
Temporary files go under TMPDIR (or the system temp location) and are removed."""
import math, os, subprocess, sys, tempfile, unittest
from pathlib import Path
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GEN = os.path.join(ROOT, "loomwork.py")
sys.path.insert(0, ROOT)
import loomwork  # noqa: E402


def _open(path):
    """Open an image, read it fully and close the file."""
    with Image.open(path) as im:
        im.load()
        return im


def pixels(im):
    px = im.load()
    return [px[x, y] for y in range(im.size[1]) for x in range(im.size[0])]


def run(*args):
    return subprocess.run([sys.executable, "-W", "error::DeprecationWarning",
                           "-I", GEN] + list(args), capture_output=True, text=True)


class T(unittest.TestCase):
    def setUp(self):
        self._d = tempfile.TemporaryDirectory(prefix="normal_tmp")
        self.d = self._d.name
    def tearDown(self):
        self._d.cleanup()
    def p(self, n):
        return os.path.join(self.d, n)
    def make(self, *extra, seed=3, size=64, name="n.png"):
        r = run("--seed", str(seed), "--size", str(size), "--out", self.p("c.png"),
                "--normal", self.p(name), *extra)
        self.assertEqual(r.returncode, 0, r.stderr)
        return _open(self.p(name))

    def test_unit_length_and_z_up(self):
        for extra in ([], ["--periodic"], ["--weave", "basket", "--strength", "30"]):
            im = self.make(*extra)
            self.assertEqual((im.mode, im.size), ("RGB", (64, 64)))
            for r, g, b in pixels(im):
                self.assertGreaterEqual(b, 128)
                v = [(c / 255 * 2 - 1) for c in (r, g, b)]
                self.assertAlmostEqual(math.sqrt(sum(c * c for c in v)), 1.0, delta=math.sqrt(3) / 255)

    def test_unit_length_quantisation_bound(self):
        worst = 0
        for sd in range(6):
            for r, g, b in pixels(self.make(seed=sd)):
                worst = max(worst, abs(math.sqrt(sum((c / 255 * 2 - 1) ** 2 for c in (r, g, b))) - 1))
        # each 8-bit channel is off by at most 1/255 in [-1,1] units, so the length by at most sqrt(3)/255
        self.assertLessEqual(worst, math.sqrt(3) / 255)
        print('worst length error x255: %.2f' % (worst * 255))

    def test_exact_wrap(self):
        # a 3x3 tiling of the height field gives, in its middle tile, exactly the tile's map
        for per in (False, True):
            for size in (16, 17):
                _, g = loomwork._weave(5, loomwork.PALETTES["indigo"], size, "auto", per)
                h = loomwork.height_field(g)
                tile = loomwork.normal_map(h)
                big = [row * 3 for row in h] * 3
                bm = loomwork.normal_map(big)
                mid = bm.crop((size, size, 2 * size, 2 * size))
                self.assertEqual(tile.tobytes(), mid.tobytes())

    def test_determinism_and_default_unchanged(self):
        a = self.make().tobytes()
        first = Path(self.p("n.png")).read_bytes()
        self.assertEqual(a, self.make().tobytes())
        self.assertEqual(first, Path(self.p("n.png")).read_bytes())
        r = run("--seed", "3", "--size", "64", "--out", self.p("plain.png"))
        self.assertEqual(r.returncode, 0)
        self.assertEqual(Path(self.p("plain.png")).read_bytes(), Path(self.p("c.png")).read_bytes())

    def test_strength(self):
        weak = self.make("--strength", "0.5").tobytes()
        strong = self.make("--strength", "20").tobytes()
        self.assertNotEqual(weak, strong)
        for bad in ("0", "-1", "nan", "inf", "101", "abc"):
            r = run("--out", self.p("x.png"), "--normal", self.p("y.png"), "--strength", bad)
            self.assertEqual(r.returncode, 2, bad)
            self.assertFalse(os.path.exists(self.p("y.png")))

    def test_refusals(self):
        r = run("--out", self.p("x.png"), "--normal", self.p("x.png"))
        self.assertEqual(r.returncode, 2); self.assertIn("different", r.stderr)
        r = run("--out", self.p("x.png"), "--preview", self.p("q.png"), "--normal", self.p("q.png"))
        self.assertEqual(r.returncode, 2)
        r = run("--out", self.p("x.png"), "--normal", self.p("../" + os.path.basename(self.d) + "/x.png"))
        self.assertEqual(r.returncode, 2)
        r = run("--out", self.p("x.png"), "--sheet", "4", "--normal", self.p("y.png"))
        self.assertEqual(r.returncode, 2); self.assertIn("--sheet", r.stderr)
        r = run("--out", self.p("x.png"), "--normal", self.p("y.svg"))
        self.assertEqual(r.returncode, 2)
        for f in ("x.png", "y.png", "y.svg"):
            self.assertFalse(os.path.exists(self.p(f)))

    def test_svg_out_and_preview_with_normal(self):
        r = run("--out", self.p("c.svg"), "--size", "16", "--preview", self.p("pv.png"), "--normal", self.p("n.png"))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(_open(self.p("n.png")).size, (16, 16))

    def test_weave_and_periodic_change_map(self):
        maps = {w: self.make("--weave", w).tobytes() for w in ("twill", "basket", "mixed")}
        self.assertEqual(len(set(maps.values())), 3)
        self.assertNotEqual(self.make().tobytes(), self.make("--periodic").tobytes())

    def test_empty_name_refused(self):
        r = run("--seed", "1", "--size", "16", "--out", self.p("o.png"),
                "--normal", "")
        self.assertEqual(r.returncode, 2)
        self.assertFalse(os.path.exists(self.p("o.png")))

    def test_direction_convention(self):
        # one raised column: left flank faces left (red < 128), right flank faces right
        n = 8
        g = [[x == 4 for x in range(n)] for _ in range(n)]
        px = loomwork.normal_map(loomwork.height_field(g)).load()
        self.assertLess(px[2, 3][0], 128); self.assertGreater(px[6, 3][0], 128)
        self.assertEqual(px[3, 3][1], 128)
        # one raised row: the flank above (smaller row) faces up, so green > 128
        g = [[y == 4 for x in range(n)] for y in range(n)]
        px = loomwork.normal_map(loomwork.height_field(g)).load()
        self.assertGreater(px[3, 2][1], 128); self.assertLess(px[3, 6][1], 128)

if __name__ == "__main__":
    unittest.main()
