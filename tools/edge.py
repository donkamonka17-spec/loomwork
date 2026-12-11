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


def esc(s):
    """Make text taken from a file name or file content safe to print on one line.

    Printable ASCII (space to tilde, backslash included) is kept as is. Every other
    character becomes a backslash escape: \\xNN for code points below 256 (and for the
    bytes Python smuggles into a name as lone surrogates), \\uNNNN above that, \\UNNNNNNNN
    beyond the BMP. Newline, CR, ESC and BEL can no longer start a fake output line or
    drive a terminal. A literal backslash is not doubled, so the mapping is not reversible."""
    out = []
    for ch in str(s):
        o = ord(ch)
        if 0x20 <= o <= 0x7E:
            out.append(ch)
        elif o < 0x100:
            out.append("\\x%02x" % o)
        elif 0xDC80 <= o <= 0xDCFF:
            out.append("\\x%02x" % (o - 0xDC00))
        elif o < 0x10000:
            out.append("\\u%04x" % o)
        else:
            out.append("\\U%08x" % o)
    return "".join(out)


if len(sys.argv) != 3:
    sys.exit("usage: python3 -I tools/edge.py TILE.png REPEAT3X3.png")
try:
    im = Image.open(sys.argv[1]).convert("RGB")
except (OSError, ValueError) as e:  # UnidentifiedImageError is an OSError
    sys.stderr.write("edge: cannot read %s: %s\n" % (esc(sys.argv[1]), esc(e)))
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
try:
    t.save(sys.argv[2])
except (OSError, ValueError) as e:
    sys.stderr.write("edge: cannot write %s: %s\n" % (esc(sys.argv[2]), esc(e)))
    sys.exit(2)
print("wrote", esc(sys.argv[2]), t.size)
print("distinct colours:", len(im.getcolors(w * h)))
