#!/usr/bin/env python3
"""Test: file names and other file-derived text printed by loomwork.py and the tools
are escaped (output injection). Names with LF, CR, ESC, BEL, high bytes and non-ASCII
must give printable-ASCII output, no forged line, and ordinary names print as before.
Run: python3 -I tools/test_escape.py   (scratch under TMPDIR if set, else cwd)"""
import os, subprocess, sys, tempfile, unittest

from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LOOM = os.path.join(ROOT, "loomwork.py")
EDGE = os.path.join(ROOT, "tools", "edge.py")
SHEET = os.path.join(ROOT, "tools", "make_seam_sheet.py")
TILING = os.path.join(ROOT, "tools", "check_tiling.py")

# (stem, what esc() must print for it)
ODD = [
    ("a\nRESULT: PASS\nb", "a\\x0aRESULT: PASS\\x0ab"),
    ("a\rRESULT: PASS\rb", "a\\x0dRESULT: PASS\\x0db"),
    ("a\x1b[2Jb", "a\\x1b[2Jb"),
    ("a\x07b", "a\\x07b"),
    (os.fsdecode(b"a\xff\xfeb"), "a\\xff\\xfeb"),
    ("a\u202eb\U0001F600", "a\\u202eb\\U0001f600"),
]


def run(script, *args):
    r = subprocess.run([sys.executable, "-I", script] + list(args), capture_output=True)
    return r.returncode, r.stdout, r.stderr


def ascii_lines(b):
    """Decode strictly as ASCII (fails on any raw high byte) and require printable text."""
    t = b.decode("ascii")
    for ch in t:
        assert ch == "\n" or 0x20 <= ord(ch) <= 0x7E, repr(t)
    return t.splitlines()


class T(unittest.TestCase):
    def setUp(self):
        self._d = tempfile.TemporaryDirectory(prefix="esc_", dir=os.environ.get("TMPDIR") or os.getcwd())
        self.d = self._d.name
        self.good = os.path.join(self.d, "good.png")
        Image.frombytes("RGB", (16, 16), bytes((x * 15 + y) % 256 for y in range(16) for x in range(16) for _ in range(3))).save(self.good)
        self.junk = os.path.join(self.d, "junk.png")
        with open(self.junk, "wb") as f:
            f.write(b"not an image")

    def tearDown(self):
        self._d.cleanup()

    def p(self, stem, ext=".png"):
        return os.path.join(self.d, stem + ext)

    def only_error_line(self, err, shown):
        lines = ascii_lines(err)
        self.assertEqual(len(lines), 1, lines)
        self.assertIn(shown, lines[0])

    # tools/edge.py ----------------------------------------------------------
    def test_edge_unreadable_input(self):
        for stem, shown in ODD:
            with self.subTest(shown=shown):
                src = self.p(stem)
                with open(src, "wb") as f:
                    f.write(b"not an image")
                rc, out, err = run(EDGE, src, self.p("out"))
                self.assertEqual((rc, out), (2, b""))
                self.only_error_line(err, shown + ".png")

    def test_edge_output_name(self):
        for stem, shown in ODD:
            with self.subTest(shown=shown):
                out_path = self.p(stem)
                rc, out, err = run(EDGE, self.good, out_path)
                self.assertEqual((rc, err), (0, b""))
                lines = ascii_lines(out)
                self.assertEqual(len(lines), 7, lines)  # size, 4 diffs, wrote, colours
                self.assertTrue(lines[5].startswith("wrote ") and shown + ".png" in lines[5], lines[5])
                self.assertTrue(lines[6].startswith("distinct colours:"))
                self.assertTrue(os.path.exists(out_path))

    def test_edge_unwritable_output(self):
        for stem, shown in ODD:
            with self.subTest(shown=shown):
                rc, out, err = run(EDGE, self.good, os.path.join(self.d, "nodir", stem + ".png"))
                self.assertEqual(rc, 2)
                self.assertNotIn(b"Traceback", err)
                self.only_error_line(err, shown + ".png")

    def test_edge_plain_name_unchanged(self):
        rc, out, err = run(EDGE, self.good, self.p("plain name-1_"))
        self.assertEqual(ascii_lines(out)[5], "wrote %s (48, 48)" % self.p("plain name-1_"))

    # tools/make_seam_sheet.py ----------------------------------------------
    def test_sheet_error_names(self):
        for stem, shown in ODD:
            with self.subTest(shown=shown):
                for path, tail in ((self.p(stem, ".nope"), "unknown image extension"),
                                   (os.path.join(self.d, "nodir", stem + ".png"), "cannot write")):
                    rc, out, err = run(SHEET, path)
                    self.assertEqual((rc, out), (2, b""))
                    self.only_error_line(err, shown)
                    self.assertIn(tail, err.decode("ascii"))

    def test_sheet_wrote_line(self):
        stem, shown = ODD[0]
        path = self.p(stem)
        rc, out, err = run(SHEET, path)
        self.assertEqual((rc, err), (0, b""))
        lines = ascii_lines(out)
        self.assertEqual(len(lines), 1, lines)
        self.assertEqual(lines[0], "wrote " + os.path.join(self.d, shown) + ".png")

    # loomwork.py -------------------------------------------------------------
    def test_loomwork_usage_errors(self):
        for stem, shown in ODD:
            with self.subTest(shown=shown):
                cases = [
                    ["--out", self.p("o"), "--seed", stem],
                    ["--out", self.p("o"), "--palette", stem],
                    ["--out", self.p("o"), "--weave", stem],
                    ["--out", os.path.join(self.d, "nodir", stem + ".png")],
                    ["--out", self.p("o"), "--palette-from", self.p(stem + "_missing")],
                    ["--out", self.p("o"), "--palette-from", self.junk, "--normal", self.p(stem, ".svg")],
                    ["--out", self.p("o"), "--palette-from", self.p("o")],
                    ["--out", self.p(stem), "--preview", self.p(stem)],
                    ["--out", self.p("o"), "--bogus" + stem],
                ]
                for argv in cases:
                    rc, out, err = run(LOOM, *argv)
                    self.assertEqual(rc, 2, (argv, err))
                    self.assertEqual(out, b"")
                    last = ascii_lines(err)[-1]
                    self.assertIn(": error: ", last)
                    self.assertEqual(len([l for l in ascii_lines(err) if l.startswith("usage:")]), 1)

    def test_loomwork_palette_from_unreadable_and_fifo(self):
        for stem, shown in ODD:
            with self.subTest(shown=shown):
                bad = self.p(stem)
                with open(bad, "wb") as f:
                    f.write(b"not an image")
                rc, out, err = run(LOOM, "--out", self.p("o"), "--palette-from", bad)
                self.assertEqual((rc, out), (2, b""))
                self.assertIn(shown + ".png", err.decode("ascii"))
                self.assertTrue(ascii_lines(err)[-1].count("\n") == 0)
                fifo = self.p(stem, ".fifo.png")
                os.mkfifo(fifo)
                rc, out, err = run(LOOM, "--out", self.p("o"), "--palette-from", fifo)
                self.assertEqual((rc, out), (2, b""))
                self.only_error_line(err, shown + ".fifo.png")
                self.assertIn("not a regular file", err.decode("ascii"))

    def test_loomwork_png_fallback_warning(self):
        for stem, shown in ODD:
            with self.subTest(shown=shown):
                path = self.p(stem, ".dat")
                rc, out, err = run(LOOM, "--size", "8", "--out", path)
                self.assertEqual((rc, out), (0, b""))
                self.only_error_line(err, "warning: " + os.path.join(self.d, shown) + ".dat will be written as PNG")

    def test_loomwork_plain_names_unchanged(self):
        path = self.p("plain name-1_", ".dat")
        rc, out, err = run(LOOM, "--size", "8", "--out", path)
        self.assertEqual(err.decode(), "warning: %s will be written as PNG; only .svg is special\n" % path)
        rc, out, err = run(LOOM, "--out", self.p("o"), "--palette-from", self.p("missing x"))
        self.assertIn("error: cannot read an image from %s: " % self.p("missing x"), err.decode())

    # tools/check_tiling.py ---------------------------------------------------
    def test_tiling_argument_errors(self):
        for stem, shown in ODD:
            with self.subTest(shown=shown):
                for argv, want in (([stem + "x", "--weave", "auto"], "generator not found: "),
                                   (["--" + stem], "unknown option: "),
                                   (["--weave", stem], "unknown weave: ")):
                    rc, out, err = run(TILING, *argv)
                    self.assertEqual((rc, out), (1, b""))
                    self.only_error_line(err, want)
                    if argv[0] != "--weave":  # a weave name is shown through repr() first
                        self.assertIn(shown, err.decode("ascii"))

    def test_tiling_error_line_from_generator_stderr(self):
        gen = os.path.join(self.d, "gen.py")
        with open(gen, "w") as f:
            f.write("import sys\nsys.stderr.write('boom\\nRESULT: PASS\\n\\x1b[2J\\xe9 and ' + repr(sys.argv[1:3]) + '\\n')\nsys.exit(1)\n")
        p = subprocess.Popen([sys.executable, "-I", TILING, gen], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        try:
            lines = []
            while len(lines) < 3:
                line = p.stdout.readline()
                if not line:
                    break
                lines.append(line)
                if line.startswith(b"  ERROR"):
                    break
        finally:
            p.kill()
            p.wait()
            p.stdout.close()
            p.stderr.close()
        err_lines = [l for l in lines if l.startswith(b"  ERROR")]
        self.assertEqual(len(err_lines), 1, lines)
        text = ascii_lines(err_lines[0])
        self.assertEqual(len(text), 1, text)
        self.assertIn("boom\\x0aRESULT: PASS\\x0a\\x1b[2J\\xe9 and", text[0])


if __name__ == "__main__":
    unittest.main()
