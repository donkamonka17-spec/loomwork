#!/usr/bin/env python3
"""test_palettefrom_stable: does --palette-from print the same colours on this Pillow?

Run: python3 -I tools/test_palettefrom_stable.py          (exit 0 same, 1 drift)
     python3 -I tools/test_palettefrom_stable.py --print  (print the lines, to re-pin)
Three small fixture images are built from raw bytes with a fixed integer generator
(no Pillow drawing or resizing is used to make them), saved as PNG, and run through
loomwork.py --palette-from. The printed "palette:" lines are compared with
tools/fixtures/palettefrom_pinned.txt. The pin was made on one Pillow version; other
versions may print different colours (see docs/limits.html).
Scratch files: under TMPDIR if set, else the current directory.
"""
import os
from pathlib import Path
import subprocess
import sys
import tempfile

import PIL
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GEN = os.path.join(ROOT, "loomwork.py")
PIN = os.path.join(ROOT, "tools", "fixtures", "palettefrom_pinned.txt")


def rng(seed):
    s = seed
    while True:
        s = (s * 1103515245 + 12345) & 0x7FFFFFFF
        yield (s >> 8) & 0xFF


def make(name):
    w = h = 96
    r = rng({"gradient-noise": 1, "patches-noise": 2, "blend": 3}[name])
    px = bytearray()
    for y in range(h):
        for x in range(w):
            n = next(r)
            if name == "gradient-noise":      # photo-like: smooth ramps plus noise
                c = (x * 255 // (w - 1), y * 255 // (h - 1), 128 + (n - 128) // 2)
                c = tuple(min(255, max(0, v + (n - 128) // 8)) for v in c)
            elif name == "patches-noise":     # 6 muted patches, each with noise
                base = [(180, 60, 50), (60, 120, 70), (40, 60, 150),
                        (220, 200, 90), (120, 80, 140), (90, 90, 90)][(x // 32) + 3 * (y // 48)]
                c = tuple(min(255, max(0, v + (n - 128) // 6)) for v in base)
            else:                              # smooth diagonal blend of 3 colours, no noise
                t = (x + y) * 1000 // (w + h - 2)
                a, b = ((200, 40, 30), (30, 160, 90)) if t < 500 else ((30, 160, 90), (20, 40, 180))
                u = (t % 500) * 2
                c = tuple((p * (1000 - u) + q * u) // 1000 for p, q in zip(a, b))
            px += bytes(c)
    return Image.frombytes("RGB", (w, h), bytes(px))


NAMES = ["gradient-noise", "patches-noise", "blend"]
lines = []
with tempfile.TemporaryDirectory(prefix="pfstable",
                                 dir=os.environ.get("TMPDIR") or os.getcwd()) as tmp:
    for name in NAMES:
        src = os.path.join(tmp, name + ".png")
        make(name).save(src)
        r = subprocess.run([sys.executable, "-I", GEN, "--palette-from", src,
                            "--size", "16", "--out", os.path.join(tmp, "o.png")],
                           capture_output=True, text=True)
        got = [l for l in r.stdout.splitlines() if l.startswith("palette:")]
        if r.returncode != 0 or len(got) != 1:
            print("FAIL %s: exit %d %s" % (name, r.returncode, r.stderr.strip()[:200]))
            sys.exit(1)
        lines.append("%s %s" % (name, got[0]))

if "--print" in sys.argv:
    print("\n".join(lines))
    sys.exit(0)
pinned = Path(PIN).read_text().split("\n")
pinned = [l for l in pinned if l]
bad = 0
for a, b in zip(lines, pinned):
    if a != b:
        bad += 1
        print("DRIFT (Pillow %s)\n  pinned: %s\n  got:    %s" % (PIL.__version__, b, a))
if len(lines) != len(pinned):
    bad += 1
    print("DRIFT: %d lines, pin has %d" % (len(lines), len(pinned)))
print("%s: palette-from %s on Pillow %s" % ("FAIL" if bad else "ok", "differs" if bad else "matches pin", PIL.__version__))
sys.exit(1 if bad else 0)
