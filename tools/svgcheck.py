#!/usr/bin/env python3
"""Check --out FILE.svg: byte-identical reruns, and rasterising the rects
(tiny built-in rasterizer, no external tools) equals the PNG at 1x.
Usage: python3 -I tools/svgcheck.py   (exit 0 pass, 1 fail)
Scratch files: under TMPDIR if set, else the current directory (never the system temp location)."""
import os, pathlib, re, subprocess, sys, tempfile
from PIL import Image

root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
gen = os.path.join(root, "loomwork.py")
PAL = ["indigo", "madder", "moss", "ember", "slate"]
RECT = re.compile(r'<rect x="(\d+)" y="(\d+)" width="(\d+)" height="(\d+)" '
                  r'fill="#([0-9a-f]{6})"/>')


def rasterize(text):
    head = re.match(r'<svg xmlns="http://www\.w3\.org/2000/svg" width="(\d+)" '
                    r'height="(\d+)" viewBox="0 0 \d+ \d+" '
                    r'shape-rendering="crispEdges">\n', text)
    w, h = int(head.group(1)), int(head.group(2))
    img = Image.new("RGB", (w, h), (255, 0, 255))   # magenta = uncovered
    px = img.load()
    for m in RECT.finditer(text):
        x, y, rw, rh = map(int, m.groups()[:4])
        c = tuple(int(m.group(5)[i:i + 2], 16) for i in (0, 2, 4))
        for yy in range(y, y + rh):
            for xx in range(x, x + rw):
                px[xx, yy] = c
    return img


def run(args):
    return subprocess.run([sys.executable, "-I", gen] + args,
                          capture_output=True, text=True)


bad = []
with tempfile.TemporaryDirectory(prefix="svgcheck",
                                 dir=os.environ.get("TMPDIR") or os.getcwd()) as tmp:
    for s in range(1, 13):
        pal = PAL[(s - 1) % 5]
        a, b, png = (os.path.join(tmp, n) for n in ("a.svg", "b.svg", "c.png"))
        base = ["--seed", str(s), "--palette", pal, "--size", "256"]
        if any(run(base + ["--out", o]).returncode for o in (a, b, png)):
            bad.append("generator failed for seed %d" % s)
            continue
        ta, tb = pathlib.Path(a).read_bytes(), pathlib.Path(b).read_bytes()
        if ta != tb:
            bad.append("seed %d: svg not byte-identical" % s)
        text = ta.decode("ascii")
        if re.search(r"<!--|<\?xml|<metadata|generator", text):
            bad.append("seed %d: forbidden metadata/comment" % s)
        if rasterize(text).tobytes() != Image.open(png).convert("RGB").tobytes():
            bad.append("seed %d: svg raster differs from png" % s)
        ref = os.path.join(root, "gallery", "cloth_%02d.png" % s)
        if Image.open(ref).convert("RGB").tobytes() != Image.open(png).convert("RGB").tobytes():
            bad.append("seed %d: png differs from gallery" % s)
print("svg: 12 cloths checked,", len(bad), "problem(s)")
for x in bad:
    print("  -", x)
print("FAIL" if bad else "PASS")
sys.exit(1 if bad else 0)
