#!/usr/bin/env python3
"""Tests for tools/relight.py. Run: python3 -W error::DeprecationWarning -I tools/test_relight.py
Temporary files go under TMPDIR and are removed."""
import os, subprocess, sys, tempfile, unittest
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GEN = os.path.join(ROOT, "loomwork.py")
REL = os.path.join(ROOT, "tools", "relight.py")
sys.path.insert(0, os.path.join(ROOT, "tools"))
import relight  # noqa: E402


def run(script, *args):
    return subprocess.run([sys.executable, "-W", "error::DeprecationWarning", "-I", script]
                          + list(args), capture_output=True, text=True)


class T(unittest.TestCase):
    def setUp(self):
        self._d = tempfile.TemporaryDirectory(prefix="relight_tmp")
        self.d = self._d.name
        r = run(GEN, "--seed", "3", "--size", "32", "--out", self.p("c.png"),
                "--normal", self.p("n.png"), "--height", self.p("h.png"))
        self.assertEqual(r.returncode, 0, r.stderr)
    def tearDown(self):
        self._d.cleanup()
    def p(self, n):
        return os.path.join(self.d, n)
    def rel(self, *a):
        return run(REL, *a)
    def bytes(self, n):
        with open(self.p(n), "rb") as f:
            return f.read()

    def test_flat_uniform(self):
        flat = Image.new("RGB", (16, 16), (128, 128, 255))
        im = relight.relight(flat, None, None, 30, 50)
        self.assertEqual(len(set(im.tobytes()[i:i + 3] for i in range(0, 768, 3))), 1)
        h = Image.new("L", (16, 16), 100)
        b = relight.relight(flat, h).tobytes()
        self.assertEqual(len(set(b[i:i + 3] for i in range(0, len(b), 3))), 1)

    def test_flipped_light_differs(self):
        n = Image.open(self.p("n.png")).convert("RGB")
        a = relight.relight(n, angle=45).tobytes()
        b = relight.relight(n, angle=225).tobytes()
        self.assertNotEqual(a, b)

    def test_height_changes_output(self):
        n = Image.open(self.p("n.png")).convert("RGB")
        h = Image.open(self.p("h.png")).convert("L")
        self.assertNotEqual(relight.relight(n).tobytes(), relight.relight(n, h).tobytes())

    def test_deterministic_bytes(self):
        args = ["--height", self.p("h.png"), "--angle", "120", "--tile", "2"]
        for name in ("a.png", "b.png"):
            r = self.rel(self.p("n.png"), "--out", self.p(name), *args)
            self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.bytes("a.png"), self.bytes("b.png"))
        self.assertNotIn(b"tEXt", self.bytes("a.png"))

    def test_tiling_seam_free(self):
        r = self.rel(self.p("n.png"), "--out", self.p("t.png"), "--tile", "2", "--angle", "60")
        self.assertEqual(r.returncode, 0, r.stderr)
        im = Image.open(self.p("t.png"))
        self.assertEqual(im.size, (64, 64))
        px = im.load()
        def d(a, b):
            return max(abs(a[i] - b[i]) for i in range(3))
        seam = max(d(px[31, y], px[32, y]) for y in range(64))
        seam = max(seam, max(d(px[x, 31], px[x, 32]) for x in range(64)))
        inner = max(max(d(px[x, y], px[x + 1, y]) for x in range(31) for y in range(32)),
                    max(d(px[x, y], px[x, y + 1]) for x in range(32) for y in range(31)))
        self.assertLessEqual(seam, inner)
        # tile is the lit tile repeated exactly
        self.assertEqual(im.crop((0, 0, 32, 32)).tobytes(), im.crop((32, 32, 64, 64)).tobytes())

    def test_bad_inputs(self):
        with open(self.p("bad.png"), "wb") as fh:
            fh.write(b"not a png")
        Image.new("L", (32, 32)).save(self.p("gray.png"))
        Image.new("L", (8, 8)).save(self.p("small.png"))
        cases = [
            [self.p("missing.png"), "--out", self.p("o.png")],
            [self.p("bad.png"), "--out", self.p("o.png")],
            [self.p("gray.png"), "--out", self.p("o.png")],
            [self.p("n.png"), "--out", self.p("o.png"), "--height", self.p("small.png")],
            [self.p("n.png"), "--out", self.p("o.png"), "--height", self.p("n.png")],
            [self.p("n.png"), "--out", self.p("o.png"), "--angle", "nan"],
            [self.p("n.png"), "--out", self.p("o.png"), "--angle", "x"],
            [self.p("n.png"), "--out", self.p("o.png"), "--elevation", "0"],
            [self.p("n.png"), "--out", self.p("o.png"), "--tile", "1.5"],
            [self.p("n.png"), "--out", self.p("o.png"), "--tile", "9"],
            [self.p("n.png"), "--out", self.p("n.png")],
            [self.p("n.png"), "--out", self.p("nodir/o.png")],
            [self.p("n.png")],
        ]
        for c in cases:
            r = self.rel(*c)
            self.assertEqual(r.returncode, 2, (c, r.stderr))
            self.assertNotIn("Traceback", r.stderr, c)
            self.assertTrue(r.stderr.strip(), c)
        self.assertFalse(os.path.exists(self.p("o.png")))

    def test_mutation_light_sign_is_caught(self):
        """Mutate light_vector (negate x and y, the 180 degree flip); the flip test must see it."""
        n = Image.open(self.p("n.png")).convert("RGB")
        good = relight.relight(n, angle=45).tobytes()
        orig = relight.light_vector
        relight.light_vector = lambda a, e: (lambda v: (-v[0], -v[1], v[2]))(orig(a, e))
        try:
            mutated = relight.relight(n, angle=45).tobytes()
        finally:
            relight.light_vector = orig
        self.assertNotEqual(good, mutated)
        self.assertEqual(mutated, relight.relight(n, angle=225).tobytes())

    def test_tilted_normal_brightest_angle(self):
        """A hand-made normal tilted toward a side is brightest when the light comes from that side."""
        # x/y of 0.6 (byte 204 high, 51 low), z 0.8 (byte 230); flat-ish y or x is 128 (about 0)
        tilts = {0: (204, 128, 230), 90: (128, 204, 230), 180: (51, 128, 230), 270: (128, 51, 230)}
        for want, rgb in tilts.items():
            im = Image.new("RGB", (4, 4), rgb)
            vals = {a: relight.relight(im, None, None, a, 30).getpixel((0, 0))[0]
                    for a in (0, 90, 180, 270)}
            best = max(vals, key=vals.get)
            self.assertEqual(best, want, (want, vals))
            self.assertEqual(sorted(vals.values())[-1] > sorted(vals.values())[-2], True, vals)

    def test_flat_brightness_follows_elevation(self):
        """Flat map, grey 200 base: value is 200 * (ambient + 0.8 * sin(elevation)), 8-bit tolerance."""
        import math
        flat = Image.new("RGB", (4, 4), (128, 128, 255))
        for ele in (10, 30, 60, 90):
            for ang in (0, 123):
                got = relight.relight(flat, None, None, ang, ele).getpixel((1, 1))
                want = 200 * (relight.AMBIENT + 0.8 * math.sin(math.radians(ele)))
                for c in got:
                    self.assertLessEqual(abs(c - want), 2, (ele, ang, got, want))


if __name__ == "__main__":
    unittest.main()
