#!/usr/bin/env python3
"""Test: --palette-from on 16-bit grayscale images (PNG and TIFF, mode I;16).
Run: python3 -I tools/test_palette_inputs.py
Scratch files: under TMPDIR if set, else the current directory."""
import os, struct, subprocess, sys, tempfile, unittest, zlib

from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GEN = os.path.join(ROOT, "loomwork.py")


def gray16_png(path, w, h, f):
    raw = b"".join(b"\0" + b"".join(struct.pack(">H", f(x, y)) for x in range(w))
                   for y in range(h))
    def ch(t, b):
        return struct.pack(">I", len(b)) + t + b + struct.pack(">I", zlib.crc32(t + b))
    with open(path, "wb") as fh:
        fh.write(b"\x89PNG\r\n\x1a\n" + ch(b"IHDR", struct.pack(">IIBBBBB", w, h, 16, 0, 0, 0, 0))
                 + ch(b"IDAT", zlib.compress(raw)) + ch(b"IEND", b""))


class T(unittest.TestCase):
    def setUp(self):
        self._d = tempfile.TemporaryDirectory(prefix="palin_", dir=os.environ.get("TMPDIR") or os.getcwd())
        self.d = self._d.name
    def tearDown(self):
        self._d.cleanup()
    def run_pf(self, path):
        return subprocess.run([sys.executable, "-I", GEN, "--palette-from", path, "--size", "8",
                               "--out", os.path.join(self.d, "o.png")], capture_output=True, text=True)

    def test_gray16_png_two_levels(self):
        p = os.path.join(self.d, "g.png")
        gray16_png(p, 16, 16, lambda x, y: 5000 if x < 8 else 60000)
        r = self.run_pf(p)
        self.assertEqual(r.returncode, 0, r.stderr[-200:])
        self.assertIn("palette: #131313,#eaeaea", r.stdout)

    def test_gray16_png_four_levels_distinct(self):
        p = os.path.join(self.d, "g4.png")
        gray16_png(p, 16, 16, lambda x, y: 15000 * (x // 4 + 1))
        r = self.run_pf(p)
        self.assertEqual(r.returncode, 0, r.stderr[-200:])
        self.assertEqual(len(r.stdout.split("palette: ")[1].split("\n")[0].split(",")), 4)

    def test_gray16_tiff_two_levels(self):
        p = os.path.join(self.d, "g.tif")
        im = Image.frombytes("I;16", (16, 16), b"".join(
            struct.pack("<H", 4000 if x < 8 else 60000) for y in range(16) for x in range(16)))
        im.save(p)
        r = self.run_pf(p)
        self.assertEqual(r.returncode, 0, r.stderr[-200:])
        self.assertIn("palette: #0f0f0f,#eaeaea", r.stdout)

    def test_gray16_flat_still_refused(self):
        p = os.path.join(self.d, "f.png")
        gray16_png(p, 16, 16, lambda x, y: 30000)
        r = self.run_pf(p)
        self.assertEqual(r.returncode, 2)
        self.assertIn("fewer than 2 distinct colours", r.stderr)

    def _save(self, mode, vals, name):
        p = os.path.join(self.d, name)
        im = Image.new(mode, (16, 16))
        im.putdata([vals[0] if x < 8 else vals[1] for y in range(16) for x in range(16)])
        im.save(p)
        return p

    def test_int32_tiff_two_levels_scaled_by_range(self):
        r = self.run_pf(self._save("I", (100000, 3000000), "i.tif"))
        self.assertEqual(r.returncode, 0, r.stderr[-200:])
        self.assertIn("palette: #000000,#ffffff", r.stdout)

    def test_float_tiff_two_levels_scaled_by_range(self):
        r = self.run_pf(self._save("F", (0.25, 0.75), "f.tif"))
        self.assertEqual(r.returncode, 0, r.stderr[-200:])
        self.assertIn("palette: #000000,#ffffff", r.stdout)

    def test_int32_and_float_flat_refused(self):
        for mode, v, n in (("I", (70000, 70000), "i.tif"), ("F", (0.5, 0.5), "f.tif")):
            r = self.run_pf(self._save(mode, v, n))
            self.assertEqual(r.returncode, 2)
            self.assertIn("fewer than 2 distinct colours", r.stderr)

    def test_float_nan_refused_one_line(self):
        r = self.run_pf(self._save("F", (0.0, float("nan")), "n.tif"))
        self.assertEqual(r.returncode, 2)
        self.assertIn("not finite", r.stderr.strip().splitlines()[-1])
        self.assertNotIn("Traceback", r.stderr)


if __name__ == "__main__":
    unittest.main()
