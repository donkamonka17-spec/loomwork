#!/usr/bin/env python3
"""edge: compare the edges of a tile and write a 3x3 repeat of it.
Usage: python3 -I tools/edge.py TILE.png REPEAT3X3.png
Prints the size (and whether both sides are powers of two), the mean absolute
difference (0 to 255) of first vs last column, first vs last row, and last vs
second column and row, then writes the 3x3 repeat and counts distinct colours.
An unreadable input gives a one-line message and exit 2.
Mirrored tiles (the default) should show 0.0 for first vs last; --periodic tiles
should show 0.0 for last vs second. Needs Pillow."""
import sys
from PIL import Image, ImageChops, ImageStat

if len(sys.argv) != 3:
    sys.exit("usage: python3 -I tools/edge.py TILE.png REPEAT3X3.png")
try:
    im = Image.open(sys.argv[1]).convert("RGB")
except (OSError, ValueError) as e:  # UnidentifiedImageError is an OSError
    sys.stderr.write("edge: cannot read %s: %s\n" % (sys.argv[1], e))
    sys.exit(2)
w, h = im.size
if w < 2 or h < 2:
    sys.exit("tile must be at least 2 pixels on each side")
print("size", w, h, "pow2" if (w & (w - 1) == 0 and h & (h - 1) == 0) else "NOT pow2")


def diff(a, b):
    return sum(ImageStat.Stat(ImageChops.difference(a, b)).mean) / 3


col = lambda x: im.crop((x, 0, x + 1, h))
row = lambda y: im.crop((0, y, w, y + 1))
print("col 0 vs last:", round(diff(col(0), col(w - 1)), 2))
print("row 0 vs last:", round(diff(row(0), row(h - 1)), 2))
print("col last vs 1 (periodic check):", round(diff(col(w - 1), col(1)), 2))
print("row last vs 1 (periodic check):", round(diff(row(h - 1), row(1)), 2))
t = Image.new("RGB", (3 * w, 3 * h))
for i in range(3):
    for j in range(3):
        t.paste(im, (i * w, j * h))
t.save(sys.argv[2])
print("wrote", sys.argv[2], t.size)
print("distinct colours:", len(im.getcolors(w * h)))
