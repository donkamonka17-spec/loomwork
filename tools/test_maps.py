#!/usr/bin/env python3
"""Tests for --roughness / --ao / --height. Run: python3 -I -W error::DeprecationWarning tools/test_maps.py
Temporary files go under TMPDIR (or the system temp location) and are removed."""
import os, subprocess, sys, tempfile, unittest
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


def run(*args):
    return subprocess.run([sys.executable, "-W", "error::DeprecationWarning",
                           "-I", GEN] + list(args), capture_output=True, text=True)


def height(seed, size, per):
    _, g = loomwork._weave(seed, loomwork.PALETTES["indigo"], size, "auto", per)
    return loomwork.height_field(g)


def slow_ao(h, r):
    """Slow reference for ao_map: direct wrapped (2r+1)^2 sum per pixel."""
    n, w = len(h), 2 * r + 1
    out = bytearray()
    for y in range(n):
        for x in range(n):
            s = sum(h[(y + dy) % n][(x + dx) % n] for dy in range(-r, r + 1) for dx in range(-r, r + 1))
            cav = max(0, s - w * w * h[y][x])
            out.append(255 - min(255, (255 * 2 * cav) // (64 * w * w)))
    return bytes(out)


class T(unittest.TestCase):
    def setUp(self):
        self._d = tempfile.TemporaryDirectory(prefix="maps_tmp")
        self.d = self._d.name
    def tearDown(self):
        self._d.cleanup()
    def p(self, n):
        return os.path.join(self.d, n)
    def make(self, *extra, seed=3, size=64):
        r = run("--seed", str(seed), "--size", str(size), "--out", self.p("c.png"), *extra)
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_grayscale_and_size(self):
        self.make("--roughness", self.p("r.png"), "--ao", self.p("a.png"))
        for f in ("r.png", "a.png"):
            im = _open(self.p(f))
            self.assertEqual((im.mode, im.size), ("L", (64, 64)))
        self.assertGreater(len(set(_open(self.p("r.png")).tobytes())), 1)
        self.assertGreater(len(set(_open(self.p("a.png")).tobytes())), 1)

    def test_exact_wrap_3x3(self):
        for per in (False, True):
            for size in (16, 17):
                h = height(5, size, per)
                big = [row * 3 for row in h] * 3
                box = (size, size, 2 * size, 2 * size)
                for fn in (loomwork.roughness_map, loomwork.height_map, lambda x: loomwork.ao_map(x, 2),
                           lambda x: loomwork.ao_map(x, 5)):
                    self.assertEqual(fn(h).tobytes(), fn(big).crop(box).tobytes())

    def test_ao_matches_slow_reference(self):
        for per in (False, True):
            for size, seed, rad in ((16, 1, 1), (17, 5, 2), (33, 2, 5), (33, 4, 16), (64, 0, 2), (65, 3, 7)):
                h = height(seed, size, per)
                self.assertEqual(loomwork.ao_map(h, rad).tobytes(), slow_ao(h, rad), (per, size, rad))
        # radius at or beyond the size wraps more than once (not reachable from
        # the CLI, which needs 2r+1 <= size, but ao_map is a function too)
        for size, rad in ((3, 1), (3, 3), (4, 9), (5, 0), (7, 20)):
            h = height(1, size, True)
            self.assertEqual(loomwork.ao_map(h, rad).tobytes(), slow_ao(h, rad), (size, rad))
        flat = loomwork.height_field([[True] * 12 for _ in range(12)])
        self.assertEqual(loomwork.ao_map(flat, 3).tobytes(), slow_ao(flat, 3))

    def test_flat_is_constant(self):
        for v in (False, True):
            h = loomwork.height_field([[v] * 12 for _ in range(12)])
            self.assertEqual(len(set(loomwork.roughness_map(h).tobytes())), 1)
            self.assertEqual(set(loomwork.ao_map(h).tobytes()), {255})

    def test_height_map(self):
        self.make("--height", self.p("h.png"), "--roughness", self.p("r.png"),
                  "--ao", self.p("a.png"), "--normal", self.p("n.png"))
        im = _open(self.p("h.png"))
        self.assertEqual((im.mode, im.size), ("L", (64, 64)))
        h = height(3, 64, False)
        want = bytes((v * 255 + 32) // 64 for r in h for v in r)
        self.assertEqual(im.tobytes(), want)
        self.assertGreater(len(set(want)), 1)
        self.assertEqual(set(loomwork.height_map([[0] * 9] * 9).tobytes()), {0})
        self.assertEqual(set(loomwork.height_map([[64] * 9] * 9).tobytes()), {255})
        a = Path(self.p("h.png")).read_bytes()
        self.make("--height", self.p("h.png"))
        self.assertEqual(a, Path(self.p("h.png")).read_bytes())

    def test_range(self):
        self.make("--roughness", self.p("r.png"), "--rough-range", "0.2", "0.6")
        vals = set(_open(self.p("r.png")).tobytes())
        self.assertGreaterEqual(min(vals), 51); self.assertLessEqual(max(vals), 153)
        self.make("--roughness", self.p("r2.png"), "--rough-range", "0.5", "0.5")
        self.assertEqual(set(_open(self.p("r2.png")).tobytes()), {128})
        for bad in (("0.6", "0.2"), ("-0.1", "0.5"), ("0", "1.5"), ("nan", "1"), ("a", "b")):
            r = run("--out", self.p("x.png"), "--roughness", self.p("y.png"), "--rough-range", *bad)
            self.assertEqual(r.returncode, 2, bad)
            self.assertFalse(os.path.exists(self.p("y.png")))

    def test_ao_radius(self):
        self.make("--ao", self.p("a2.png"), "--ao-radius", "2")
        self.make("--ao", self.p("a6.png"), "--ao-radius", "6")
        self.assertNotEqual(Path(self.p("a2.png")).read_bytes(), Path(self.p("a6.png")).read_bytes())
        for bad in ("0", "-1", "17", "x", "1.5"):
            r = run("--out", self.p("x.png"), "--ao", self.p("y.png"), "--ao-radius", bad)
            self.assertEqual(r.returncode, 2, bad)
        r = run("--out", self.p("x.png"), "--ao-radius", "99")  # only checked with --ao
        self.assertEqual(r.returncode, 0, r.stderr)
        r = run("--size", "8", "--out", self.p("x.png"), "--ao", self.p("y.png"), "--ao-radius", "5")
        self.assertEqual(r.returncode, 2)
        self.assertFalse(os.path.exists(self.p("y.png")))

    def test_deterministic_and_default_unchanged(self):
        self.make("--roughness", self.p("r.png"), "--ao", self.p("a.png"))
        first = [Path(self.p(f)).read_bytes() for f in ("c.png", "r.png", "a.png")]
        self.make("--roughness", self.p("r.png"), "--ao", self.p("a.png"))
        self.assertEqual(first, [Path(self.p(f)).read_bytes() for f in ("c.png", "r.png", "a.png")])
        self.make()
        self.assertEqual(first[0], Path(self.p("c.png")).read_bytes())

    def test_combine_with_normal(self):
        self.make("--normal", self.p("n.png"), "--roughness", self.p("r.png"), "--ao", self.p("a.png"),
                  "--preview", self.p("pv.png"))
        self.make("--normal", self.p("n2.png"))
        self.assertEqual(Path(self.p("n.png")).read_bytes(), Path(self.p("n2.png")).read_bytes())
        for f in ("r.png", "a.png", "pv.png"):
            self.assertTrue(os.path.exists(self.p(f)))
        # svg out is fine alongside the PNG maps
        r = run("--size", "16", "--out", self.p("c.svg"), "--roughness", self.p("r3.png"), "--ao", self.p("a3.png"))
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_refusals(self):
        o, x = self.p("o.png"), self.p("x.png")
        cases = [
            ["--out", o, "--roughness", o], ["--out", o, "--ao", o],
            ["--out", o, "--roughness", x, "--ao", x],
            ["--out", o, "--normal", x, "--ao", x],
            ["--out", o, "--normal", x, "--roughness", x],
            ["--out", o, "--preview", x, "--ao", x],
            ["--out", o, "--ao", self.p("../" + os.path.basename(self.d) + "/o.png")],
            ["--out", o, "--roughness", ""], ["--out", o, "--ao", ""],
            ["--out", o, "--roughness", self.p("r.svg")], ["--out", o, "--ao", self.p("a.svg")],
            ["--out", o, "--sheet", "4", "--roughness", x], ["--out", o, "--sheet", "4", "--ao", x],
            ["--out", o, "--height", o], ["--out", o, "--height", x, "--ao", x],
            ["--out", o, "--height", x, "--normal", x], ["--out", o, "--height", ""],
            ["--out", o, "--height", self.p("h.svg")],
            ["--out", o, "--sheet", "4", "--height", x], ["--out", o, "--height", self.d],
            ["--out", o, "--height", self.p("nodir/h.png")],
            ["--out", o, "--roughness", self.d], ["--out", o, "--ao", self.p("nodir/a.png")],
        ]
        for c in cases:
            r = run(*c)
            self.assertEqual(r.returncode, 2, c)
            self.assertTrue(r.stderr.strip(), c)
        for f in ("o.png", "x.png", "r.svg", "a.svg"):
            self.assertFalse(os.path.exists(self.p(f)), f)

    def test_same_file_via_link(self):
        self.make()
        os.link(self.p("c.png"), self.p("hard.png"))
        r = run("--out", self.p("c.png"), "--ao", self.p("hard.png"))
        self.assertEqual(r.returncode, 2); self.assertIn("different", r.stderr)

    def test_ux_warnings_and_palette_message(self):
        r = run("--size", "16", "--out", self.p("a.JPG"), "--preview", self.p("b.png"),
                "--ao", self.p("c.bmp"))
        self.assertEqual(r.returncode, 0, r.stderr)
        w = [l for l in r.stderr.splitlines() if l.startswith("warning:")]
        self.assertEqual(len(w), 2, r.stderr)
        self.assertIn("a.JPG will be written as PNG; only .svg is special", w[0])
        self.assertIn("c.bmp", w[1])
        r = run("--size", "16", "--out", self.p("ok.PNG"), "--preview", self.p("ok.svg"))
        self.assertEqual(r.returncode, 0, r.stderr); self.assertEqual(r.stderr, "")
        r = run("--size", "16", "--palette", "Indigo", "--out", self.p("z.png"))
        self.assertEqual(r.returncode, 2)
        self.assertIn("palette must be one of", r.stderr)
        self.assertIn("'Indigo'", r.stderr); self.assertIn("lowercase", r.stderr)
        self.assertIn("#102030,#a0b0c0", r.stderr)

    def test_orm_channels(self):
        for extra in ((), ("--periodic",)):
            self.make("--roughness", self.p("r.png"), "--ao", self.p("a.png"),
                      "--orm", self.p("o.png"), "--ao-radius", "3",
                      "--rough-range", "0.2", "0.7", *extra)
            im = _open(self.p("o.png"))
            self.assertEqual((im.mode, im.size), ("RGB", (64, 64)))
            r, g, b = im.split()
            self.assertEqual(r.tobytes(), _open(self.p("a.png")).tobytes())
            self.assertEqual(g.tobytes(), _open(self.p("r.png")).tobytes())
            self.assertEqual(set(b.tobytes()), {0})
            self.assertGreater(len(set(r.tobytes())), 1)

    def test_orm_alone_and_deterministic(self):
        self.make("--orm", self.p("o1.png"))
        self.make("--orm", self.p("o2.png"))
        a, b = (Path(self.p(f)).read_bytes() for f in ("o1.png", "o2.png"))
        self.assertEqual(a, b)
        r = run("--size", "16", "--out", self.p("c.png"), "--orm", self.p("x.png"), "--ao-radius", "9")
        self.assertEqual(r.returncode, 2); self.assertIn("--ao-radius", r.stderr)

    def test_orm_refusals_and_warning(self):
        r = run("--sheet", "2", "--out", self.p("s.png"), "--orm", self.p("o.png"))
        self.assertEqual(r.returncode, 2); self.assertIn("--orm cannot be used with --sheet", r.stderr)
        r = run("--out", self.p("c.png"), "--orm", self.p("o.svg"))
        self.assertEqual(r.returncode, 2); self.assertIn("--orm writes PNG only", r.stderr)
        r = run("--out", self.p("c.png"), "--orm", "")
        self.assertEqual(r.returncode, 2); self.assertIn("--orm needs a file name", r.stderr)
        for other in ("--ao", "--roughness", "--normal", "--height", "--preview"):
            r = run("--out", self.p("c.png"), "--orm", self.p("o.png"), other, self.p("o.png"))
            self.assertEqual(r.returncode, 2, other); self.assertIn("must be different files", r.stderr)
        r = run("--out", self.p("o.png"), "--orm", self.p("o.png"))
        self.assertEqual(r.returncode, 2)
        r = run("--size", "16", "--out", self.p("c.png"), "--orm", self.p("o.bmp"))
        self.assertEqual(r.returncode, 0, r.stderr); self.assertIn("o.bmp will be written as PNG", r.stderr)

if __name__ == "__main__":
    unittest.main()
