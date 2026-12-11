#!/usr/bin/env python3
"""make_seam_sheet: build docs/seams.png, 8 cloths, each as a 2x2 tiling of
loomwork --periodic output beside a 2x2 tiling of a plain crop (control).
Usage: python3 -I tools/make_seam_sheet.py [OUT.png]   (default docs/seams.png)
No resizing: every tile is drawn at its native 96 px. Same Pillow, same bytes.
The control is a 96 px square cut at a fixed offset (37, 23) from a 192 px
cloth of the same seed, palette and weave made WITHOUT --periodic. Its edges
do not match, so the joins show jumps; it is a different picture from the
periodic tile (the same seed gives a different cloth with --periodic).
Caption numbers are measured here: edge pixels of the crop that differ from
the opposite edge, out of 96, left-right / top-bottom.
Temporary files go under TMPDIR if set, else the current directory.
"""
import os, subprocess, sys, tempfile
from PIL import Image, ImageDraw

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GEN = os.path.join(ROOT, "loomwork.py")
S = 96                    # tile side, pixels
OFF = (37, 23)            # crop offset in the 2S cloth
GAP, PAD, CAP = 12, 16, 42
# (seed, palette, weave)
CLOTHS = [(1, "madder", "twill"), (2, "indigo", "twill"), (3, "moss", "twill"),
          (4, "ember", "basket"), (5, "slate", "basket"),
          (6, "madder", "mixed"), (7, "indigo", "mixed"), (8, "moss", "mixed")]
BG, FG = (244, 241, 234), (40, 36, 32)


def make(seed, pal, weave, size, periodic, out):
    cmd = [sys.executable, "-I", GEN, "--seed", str(seed), "--palette", pal,
           "--size", str(size), "--weave", weave, "--out", out]
    if periodic:
        cmd.append("--periodic")
    subprocess.run(cmd, check=True, capture_output=True)
    return Image.open(out).convert("RGB")


def tile2x2(t):
    w, h = t.size
    im = Image.new("RGB", (2 * w, 2 * h))
    for x in (0, w):
        for y in (0, h):
            im.paste(t, (x, y))
    return im


def mismatch(c):
    p = c.load()
    n = c.size[0]
    return (sum(p[n - 1, y] != p[0, y] for y in range(n)),
            sum(p[x, n - 1] != p[x, 0] for x in range(n)))


def build(tmp):
    cells = []
    for seed, pal, weave in CLOTHS:
        per = make(seed, pal, weave, S, True, os.path.join(tmp, "p.png"))
        big = make(seed, pal, weave, 2 * S, False, os.path.join(tmp, "b.png"))
        crop = big.crop((OFF[0], OFF[1], OFF[0] + S, OFF[1] + S))
        cells.append((seed, pal, weave, tile2x2(per), tile2x2(crop), mismatch(crop)))
    bw = 4 * S + GAP                      # two 2x2 blocks (each 2*S) and a gap
    cw, ch = bw, 2 * S + CAP + 18
    W = PAD * 2 + 2 * cw + GAP * 2
    H = PAD * 2 + 22 + 4 * ch + 3 * GAP
    sheet = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(sheet)
    d.text((PAD, PAD), "loomwork --periodic, 2x2 tiled (left), beside a plain crop, 2x2 tiled (right). "
           "Native size, 96 px tiles.", fill=FG)
    for i, (seed, pal, weave, a, b, mm) in enumerate(cells):
        col, row = i % 2, i // 2
        x = PAD + col * (cw + GAP * 2)
        y = PAD + 22 + row * (ch + GAP)
        d.text((x, y), "seed %d, %s, --weave %s" % (seed, pal, weave), fill=FG)
        sheet.paste(a, (x, y + 16))
        sheet.paste(b, (x + 2 * S + GAP, y + 16))
        d.text((x, y + 16 + 2 * S + 3), "--periodic: tiles join", fill=FG)
        d.text((x + 2 * S + GAP, y + 16 + 2 * S + 3),
               "different cloth,", fill=FG)
        d.text((x + 2 * S + GAP, y + 16 + 2 * S + 15),
               "plain crop at a fixed offset", fill=FG)
        d.text((x + 2 * S + GAP, y + 16 + 2 * S + 27),
               "edges differ: %d/%d across, %d/%d down" % (mm[0], S, mm[1], S), fill=FG)
    return sheet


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


def fail(msg):
    print("make_seam_sheet: error: %s" % esc(msg), file=sys.stderr)
    sys.exit(2)


def main():
    args = sys.argv[1:]
    if args and args[0] in ("-h", "--help"):
        print(__doc__.split("Caption numbers")[0].rstrip())
        return 0
    if len(args) > 1:
        fail("too many arguments (usage: make_seam_sheet.py [OUT.png])")
    out = args[0] if args else os.path.join(ROOT, "docs", "seams.png")
    ext = os.path.splitext(out)[1].lower()
    if ext not in Image.registered_extensions():
        fail("%s: unknown image extension %r" % (out, ext))
    try:
        with tempfile.TemporaryDirectory(prefix="seam_tmp", dir=os.environ.get("TMPDIR") or os.getcwd()) as tmp:
            sheet = build(tmp)
            sheet.save(out)
    except (OSError, ValueError, subprocess.CalledProcessError) as e:
        fail("%s: cannot write: %s" % (out, getattr(e, "strerror", None) or e))
    print("wrote", esc(out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
