#!/usr/bin/env python3
"""Test: tools/edge.py on unreadable input (one-line message, exit 2) and on a good image.
Run: python3 -I tools/test_edge_inputs.py
Scratch files: under TMPDIR if set, else the current directory."""
import os, struct, subprocess, sys, tempfile, unittest, zlib

from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EDGE = os.path.join(ROOT, "tools", "edge.py")


class T(unittest.TestCase):
    def setUp(self):
        self._d = tempfile.TemporaryDirectory(prefix="edge_", dir=os.environ.get("TMPDIR") or os.getcwd())
        self.d = self._d.name
        self.good = os.path.join(self.d, "good.png")
        Image.frombytes("RGB", (16, 16), bytes((x * 15 + y) % 256 for y in range(16) for x in range(16) for _ in range(3))).save(self.good)
    def tearDown(self):
        self._d.cleanup()
    def put(self, name, data):
        p = os.path.join(self.d, name)
        with open(p, "wb") as fh:
            fh.write(data)
        return p
    def edge(self, path):
        return subprocess.run([sys.executable, "-I", EDGE, path, os.path.join(self.d, "out.png")],
                              capture_output=True, text=True)
    def refused(self, path):
        r = self.edge(path)
        self.assertEqual(r.returncode, 2, r.stderr[-300:])
        self.assertTrue(r.stderr.startswith("edge: cannot read "), r.stderr[-300:])
        self.assertNotIn("Traceback", r.stderr)
        self.assertEqual(len(r.stderr.strip().splitlines()), 1, r.stderr[-300:])
        self.assertEqual(r.stdout, "")

    def test_zero_byte(self):
        self.refused(self.put("zero.png", b""))
    def test_text_named_png(self):
        self.refused(self.put("text.png", b"this is not an image\n"))
    def test_truncated(self):
        with open(self.good, "rb") as fh:
            data = fh.read()
        self.refused(self.put("trunc.png", data[:len(data) // 2]))
    def test_corrupt_chunk(self):
        with open(self.good, "rb") as fh:
            data = bytearray(fh.read())
        i = data.index(b"IDAT") + 6
        data[i] ^= 0xFF
        self.refused(self.put("bad.png", bytes(data)))
    def test_good_image_still_works(self):
        r = self.edge(self.good)
        self.assertEqual(r.returncode, 0, r.stderr[-300:])
        self.assertIn("size 16 16 pow2", r.stdout)
        with Image.open(os.path.join(self.d, "out.png")) as o:
            self.assertEqual(o.size, (48, 48))


if __name__ == "__main__":
    unittest.main()
