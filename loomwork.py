#!/usr/bin/env python3
"""loomwork: tileable, mirror-symmetric woven/quilt-style PNGs (or SVG)."""
import argparse
from array import array
from itertools import accumulate, repeat
from operator import add, mul, sub
import tempfile
import math
import os
import random
import stat
import sys
from PIL import Image, ImageDraw, ImageFont

PALETTES = {
    "indigo": ["#14213d", "#274c77", "#6096ba", "#a3cef1", "#e7ecef", "#c9a227"],
    "madder": ["#3d0c11", "#8c2f39", "#b23a48", "#e5a98f", "#f6e8d8", "#2f4858"],
    "moss":   ["#1b2a1f", "#3a5a40", "#588157", "#a3b18a", "#dad7cd", "#8d6b3f"],
    "ember":  ["#1d1a2f", "#6a2c70", "#b83b5e", "#f08a5d", "#f9ed69", "#eeeeee"],
    "slate":  ["#212529", "#495057", "#868e96", "#ced4da", "#f1f3f5", "#c2255c"],
}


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
class _Parser(argparse.ArgumentParser):
    """ArgumentParser whose usage errors print the message through esc(), so an odd
    command-line argument cannot put raw control characters on stderr."""

    def error(self, message):
        self.print_usage(sys.stderr)
        self.exit(2, "%s: error: %s\n" % (self.prog, esc(message)))


def hexrgb(h):
    return tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))


def parse_palette(text):
    """A palette name, or 2 to 5 comma-separated #rrggbb colours."""
    if text in PALETTES:
        return PALETTES[text]
    parts = text.split(",")
    ok = 2 <= len(parts) <= 5 and all(
        len(c) == 7 and c[0] == "#" and
        all(ch in "0123456789abcdefABCDEF" for ch in c[1:]) for c in parts)
    if not ok:
        raise ValueError("palette must be one of %s or 2-5 colours like "
                         "#14213d,#e7ecef (got %r; names are lowercase; "
                         "a colour list is hex like #102030,#a0b0c0, each "
                         "with its #, so quote it in a shell)"
                         % (", ".join(sorted(PALETTES)), text))
    if len({c.lower() for c in parts}) != len(parts):
        raise ValueError("palette colours must all differ")
    return parts


PALETTE_PIXELS_MAX = 50_000_000  # refuse a --palette-from image with more pixels than this


def palette_from_image(path, n=5):
    """Up to n dominant colours of an image file as #rrggbb, dark to light."""
    try:
        m = os.stat(path).st_mode
    except (OSError, ValueError):
        m = stat.S_IFREG
    if not stat.S_ISREG(m) and not stat.S_ISDIR(m):
        print("loomwork: %s: error: not a regular file (FIFO, device or "
              "similar); refused" % esc(path), file=sys.stderr)
        sys.exit(2)
    try:
        with Image.open(path) as im:
            if im.width * im.height > PALETTE_PIXELS_MAX:
                raise ValueError(
                    "image is %dx%d (%d pixels); --palette-from takes at most %d"
                    % (im.width, im.height, im.width * im.height,
                       PALETTE_PIXELS_MAX))
            if im.mode.startswith("I;16"):
                # 16-bit grey: convert("RGB") would clip to 255; keep the high byte
                im = im.point(lambda v: v / 256, "L")
            elif im.mode in ("I", "F"):
                # 32-bit int / float grey: convert("RGB") would clip to 0..255;
                # stretch the image's own min..max to 0..255 instead
                if im.mode == "F" and not math.isfinite(
                        sum(array("f", im.tobytes()))):
                    raise ValueError("float image has values that are not finite")
                lo, hi = im.getextrema()
                if hi > lo:
                    k = 255.0 / (hi - lo)
                    im = im.point(lambda v: v * k - lo * k).convert("L")
                else:
                    im = im.convert("L")
            im = im.convert("RGB")
            im.thumbnail((128, 128), Image.BOX)
            q = im.quantize(colors=n, method=Image.MEDIANCUT)
            pal = q.getpalette()
            used = sorted({i for _, i in q.getcolors()})
    except (OSError, ValueError, Image.DecompressionBombError) as e:
        raise ValueError("cannot read an image from %s: %s" % (path, e))
    cols = sorted({tuple(pal[3 * i:3 * i + 3]) for i in used},
                  key=lambda c: (0.299 * c[0] + 0.587 * c[1] + 0.114 * c[2], c))
    if len(cols) < 2:
        raise ValueError("%s has fewer than 2 distinct colours" % path)
    return ["#%02x%02x%02x" % c for c in cols]


def preview(img):
    """The cloth repeated 2x2, to show how it joins."""
    w, h = img.size
    out = Image.new("RGB", (2 * w, 2 * h))
    for dy in (0, h):
        for dx in (0, w):
            out.paste(img, (dx, dy))
    return out


WEAVES = (("auto", None), ("twill", 0), ("basket", 1), ("mixed", 2))


def build(seed, palette, size, weave="auto", periodic=False):
    return _weave(seed, palette, size, weave, periodic)[0]


def _weave(seed, palette, size, weave, periodic):
    """The cloth image and the full-size grid of 'warp is over' flags."""
    rng = random.Random(seed)
    cols = [hexrgb(c) for c in palette]
    # mirrored: the first and last line are equal (a doubled line when tiled);
    # periodic: the mirror axes lie on lines 0 and size//2, so nothing repeats
    half = size // 2 + 1 if periodic else (size + 1) // 2
    # warp and weft band colours and widths over one half, mirrored later
    def bands():
        out, n = [], 0
        while n < half:
            w = rng.randint(2, max(3, size // 12))
            c = rng.randrange(len(cols))
            out.extend([c] * w)
            n += w
        return out[:half]
    warp, weft = bands(), bands()
    twill = rng.randint(2, 4)
    block = rng.randint(4, max(5, size // 8))
    mode = rng.randrange(3)
    forced = dict(WEAVES)[weave]
    if forced is not None:
        mode = forced  # the draw above still happens, so other choices keep their values
    q = [[None] * half for _ in range(half)]
    ov = [[False] * half for _ in range(half)]
    for y in range(half):
        for x in range(half):
            a, b = warp[x], weft[y]
            over = ((x + y) // 1 % (2 * twill)) < twill
            if mode == 1:
                over = ((x // block) + (y // block)) % 2 == 0
            elif mode == 2:
                over = (x // block + y // block) % 2 == 0 and over or \
                       (x // block + y // block) % 2 == 1 and not over
            ov[y][x] = bool(over)
            c = cols[a] if over else cols[b]
            # diamond stitch accent
            d = abs(x - half // 2) % block + abs(y - half // 2) % block
            if d == block // 2:
                c = tuple((v * 3 + 255) // 4 if (x + y) % 2 else v * 3 // 4
                          for v in c)
            q[y][x] = c
    img = Image.new("RGB", (size, size))
    px = img.load()
    grid = [[False] * size for _ in range(size)]
    for y in range(size):
        for x in range(size):
            if periodic:
                qx = x if x < half else size - x
                qy = y if y < half else size - y
            else:
                qx = x if x < half else size - 1 - x
                qy = y if y < half else size - 1 - y
            px[x, y] = q[qy][qx]
            grid[y][x] = ov[qy][qx]
    return img, grid


def height_field(over):
    """Integer heights 0..64 from the warp-over flags: the flags (0 or 4),
    softened by a wrapped [1,2,1] x [1,2,1] filter so threads have a rounded
    profile (the two filters sum to 16, so 0..64). A model of the weave, not
    measured or real geometry."""
    n = len(over)
    h = []
    for row in over:
        r = [4 * int(v) for v in row]
        h.append(list(map(add, map(add, r[-1:] + r[:-1], map(mul, repeat(2), r)),
                          r[1:] + r[:1])))
    out = []
    for y in range(n):
        out.append(list(map(add, map(add, h[y - 1], map(mul, repeat(2), h[y])),
                            h[(y + 1) % n])))
    return out


def normal_map(height, strength=4.0):
    """Tangent-space normal map (RGB, z up, +Y up = OpenGL convention: green
    grows towards the top of the image) from an integer height grid scaled to
    0..1 (the grid holds 0..64). Central differences wrap around the
    edges, so the map tiles exactly."""
    n = len(height)
    img = Image.new("RGB", (n, n))
    px = img.load()
    k = strength / (2.0 * 64)  # height 0..64 -> 0..1; two pixels per difference
    for y in range(n):
        up, dn, row = height[(y - 1) % n], height[(y + 1) % n], height[y]
        for x in range(n):
            gx = (row[(x + 1) % n] - row[(x - 1) % n]) * k
            gy = (dn[x] - up[x]) * k      # rows grow downwards
            nx, ny, nz = -gx, gy, 1.0     # +Y up: ny = d(height)/d(row)
            ln = math.sqrt(nx * nx + ny * ny + nz * nz)
            px[x, y] = tuple(int(math.floor((c / ln * 0.5 + 0.5) * 255 + 0.5))
                             for c in (nx, ny, nz))
    return img


def roughness_map(height, lo=0.45, hi=0.9):
    """8-bit grey roughness from the height grid: raised threads get lo,
    recessed ones hi, linear between. Model values, not measured. A flat
    height gives one constant grey."""
    n = len(height)
    l, h8 = int(math.floor(lo * 255 + 0.5)), int(math.floor(hi * 255 + 0.5))
    img = Image.new("L", (n, n))
    px = img.load()
    for y in range(n):
        for x in range(n):
            # integer arithmetic: exact and the same everywhere
            px[x, y] = h8 - ((h8 - l) * height[y][x] * 2 + 64) // 128
    return img


def height_map(height):
    """8-bit grey of the height grid, scaled so 0 -> 0 and 64 -> 255 (the
    full range of the model, not stretched to the picture's own min and
    max). Integer arithmetic; wrapped input gives an exactly tiling map."""
    n = len(height)
    img = Image.new("L", (n, n))
    px = img.load()
    for y in range(n):
        for x in range(n):
            px[x, y] = (height[y][x] * 255 + 32) // 64
    return img


def ao_map(height, radius=2):
    """8-bit grey ambient-occlusion-style cavity term: where a pixel lies
    below the wrapped box-blurred average of its (2r+1)^2 neighbourhood it
    is darkened, in proportion to the depth (gain 2); at or above the
    average it is white (255). Wrapped, so the map tiles exactly. A model
    of the weave, not a light simulation."""
    n = len(height)
    w = 2 * radius + 1
    w2 = w * w
    # Exact integer form of the (2r+1)^2 wrapped box sum, done at C speed
    # with map/accumulate over whole rows: a horizontal running sum on each
    # wrapped row, then a vertical running sum that adds the row entering
    # the window and subtracts the one leaving it.
    hs = []
    for r in height:
        pre = [0]
        rep = r * (radius // n + 1)  # radius may exceed n: keep wrapping exact
        pre.extend(accumulate(rep[len(rep) - radius:] + r + rep[:radius]))
        hs.append(array("i", map(sub, pre[w:], pre)))
    lo = min(map(min, height))
    span = w2 * (max(map(max, height)) - lo)
    # d = box sum - w*w*height lies in -span..span; d >= 0 is the cavity
    # depth. Index 0..span for the table, negative d wraps to the white tail.
    tbl = [255 - min(255, (255 * 2 * d) // (64 * w2)) for d in range(span + 1)]
    tbl.extend([255] * (span + 1))
    get = tbl.__getitem__
    cur = [0] * n
    for d in range(-radius, radius + 1):
        cur = list(map(add, cur, hs[d % n]))
    out = bytearray()
    for y in range(n):
        if y:
            cur = list(map(add, cur, map(sub, hs[(y + radius) % n],
                                         hs[(y - radius - 1) % n])))
        out += bytes(map(get, map(sub, cur, map(mul, repeat(w2), height[y]))))
    return Image.frombytes("L", (n, n), bytes(out))


def orm_map(height, radius=2, lo=0.45, hi=0.9):
    """RGB pack of the existing maps: AO in R, roughness in G, metallic
    constant 0 in B. A channel layout convention only."""
    ao = ao_map(height, radius)
    ro = roughness_map(height, lo, hi)
    return Image.merge("RGB", (ao, ro, Image.new("L", ao.size, 0)))


def is_svg(path):
    return path.lower().endswith(".svg")


SVG_MAX_BYTES = 32 * 1024 * 1024  # refuse SVG output larger than this


class SvgTooBig(Exception):
    pass


def to_svg(img):
    """SVG text: one rect per horizontal run of same-coloured pixels.

    Raises SvgTooBig once the text would pass SVG_MAX_BYTES."""
    w, h = img.size
    total = 0
    data = img.tobytes()
    parts = ['<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" '
             'viewBox="0 0 %d %d" shape-rendering="crispEdges">' % (w, h, w, h)]
    for y in range(h):
        if total > SVG_MAX_BYTES:
            raise SvgTooBig()
        row = data[y * w * 3:(y + 1) * w * 3]
        x = 0
        while x < w:
            c = row[x * 3:x * 3 + 3]
            e = x + 1
            while e < w and row[e * 3:e * 3 + 3] == c:
                e += 1
            r = ('<rect x="%d" y="%d" width="%d" height="1" '
                 'fill="#%02x%02x%02x"/>' % (x, y, e - x, c[0], c[1], c[2]))
            total += len(r) + 1
            parts.append(r)
            x = e
    parts.append("</svg>")
    return "\n".join(parts) + "\n"


SHEET_MAX = 64      # most tiles on one sheet
SHEET_SIDE_MAX = 16384  # longest allowed side of a sheet, in pixels


def sheet_layout(n, size, seed=0):
    """Columns, rows, cell width/height and gap for an n-tile sheet."""
    cols = math.isqrt(n - 1) + 1
    rows = -(-n // cols)
    gap, label = 8, 16
    font = ImageFont.load_default()
    probe = ImageDraw.Draw(Image.new("RGB", (1, 1)))
    wide = max(probe.textlength("seed %d" % t, font=font)
               for t in (seed, seed + n - 1))
    cw, ch = max(size, 48, math.ceil(wide) + 8), size + label
    return cols, rows, cw, ch, gap


def sheet(seed, palette, size, n, weave="auto", periodic=False):
    """n cloths, seeds seed..seed+n-1, in a grid with the seed under each."""
    cols, rows, cw, ch, gap = sheet_layout(n, size, seed)
    img = Image.new("RGB", (gap + cols * (cw + gap), gap + rows * (ch + gap)),
                    (241, 243, 245))
    draw = ImageDraw.Draw(img)
    font = ImageFont.load_default()
    for i in range(n):
        s = seed + i
        x = gap + (i % cols) * (cw + gap)
        y = gap + (i // cols) * (ch + gap)
        img.paste(build(s, palette, size, weave, periodic),
                  (x + (cw - size) // 2, y))
        text = "seed %d" % s
        tw = draw.textlength(text, font=font)
        draw.text((x + (cw - tw) // 2, y + size + 2), text,
                  fill=(33, 37, 41), font=font)
    return img


def place_key(path):
    """Where a name really lands: real folder plus file name (a symlinked
    folder and its target give the same key; the file itself is not followed)."""
    return os.path.join(os.path.realpath(os.path.dirname(path) or "."),
                        os.path.basename(path))


def main():
    p = _Parser(description=__doc__)
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--palette", default=None,
                   help="name or 2-5 comma-separated #rrggbb colours "
                        "(default indigo)")
    p.add_argument("--palette-from", metavar="IMAGE",
                   help="take up to 5 dominant colours from an image file "
                        "instead of --palette; prints the colours chosen")
    p.add_argument("--size", type=int, default=256)
    p.add_argument("--weave", choices=[w for w, _ in WEAVES], default="auto",
                   help="pattern family: auto (the seed picks one, the "
                        "default), twill, basket or mixed")
    p.add_argument("--periodic", action="store_true",
                   help="make a tile that repeats without a doubled line at "
                        "the joins (the first and last lines are then not "
                        "equal; see the README)")
    p.add_argument("--out", required=True,
                   help="output file; a name ending in .svg writes SVG, "
                        "anything else PNG")
    p.add_argument("--normal", metavar="FILE",
                   help="also write a tangent-space normal map (PNG, RGB, "
                        "z up, +Y up) of the same weave, built to tile "
                        "exactly; not with --sheet")
    p.add_argument("--strength", type=float, default=4.0,
                   help="slope scale for --normal, above 0 up to 100 "
                        "(default 4)")
    p.add_argument("--roughness", metavar="FILE",
                   help="also write an 8-bit grey roughness map (PNG) from "
                        "the same height model, built to tile exactly; not "
                        "with --sheet")
    p.add_argument("--rough-range", type=float, nargs=2, metavar=("LO", "HI"),
                   default=(0.45, 0.9),
                   help="roughness of raised and of recessed threads, 0..1, "
                        "LO <= HI (default 0.45 0.9)")
    p.add_argument("--ao", metavar="FILE",
                   help="also write an 8-bit grey cavity / ambient-occlusion "
                        "style map (PNG) from the same height model, built "
                        "to tile exactly; not with --sheet")
    p.add_argument("--ao-radius", type=int, default=2,
                   help="blur radius in pixels for --ao, 1..16 (default 2)")
    p.add_argument("--orm", metavar="FILE",
                   help="also write one RGB PNG packing AO (R), roughness (G) "
                        "and a constant 0 metallic (B), from the same height "
                        "model, --ao-radius and --rough-range; not with "
                        "--sheet")
    p.add_argument("--height", metavar="FILE",
                   help="also write an 8-bit grey height map (PNG) of the "
                        "same height model (0 to 64 scaled to 0..255, not "
                        "stretched), built to tile exactly; not with --sheet")
    p.add_argument("--preview", help="also write a 2x2 tiled image here "
                                     "(.svg for SVG, else PNG)")
    p.add_argument("--sheet", type=int, metavar="N",
                   help="write a contact sheet of N cloths (1..%d), seeds "
                        "--seed to --seed+N-1, instead of one cloth" % SHEET_MAX)
    a = p.parse_args()
    if a.palette is not None and a.palette_from is not None:
        p.error("use either --palette or --palette-from, not both")
    try:
        if a.palette_from is not None:
            pal = palette_from_image(a.palette_from)
        else:
            pal = parse_palette(a.palette if a.palette is not None else "indigo")
    except ValueError as e:
        p.error(str(e))
    if not 8 <= a.size <= 4096:
        p.error("size must be 8..4096")
    if not (math.isfinite(a.strength) and 0 < a.strength <= 100):
        p.error("strength must be above 0 and at most 100")
    lo, hi = a.rough_range
    if not (math.isfinite(lo) and math.isfinite(hi) and 0 <= lo <= hi <= 1):
        p.error("--rough-range needs LO and HI with 0 <= LO <= HI <= 1")
    if (a.ao or a.orm) and (not 1 <= a.ao_radius <= 16 or 2 * a.ao_radius + 1 > a.size):
        p.error("--ao-radius must be 1..16 and fit inside the size "
                "(2*radius+1 <= size)")
    if not a.out:
        p.error("--out needs a file name")
    if a.preview is not None and not a.preview:
        p.error("--preview needs a file name")
    extras = [("--normal", a.normal), ("--roughness", a.roughness),
              ("--ao", a.ao), ("--orm", a.orm), ("--height", a.height)]
    for flag, path in extras:
        if path is None:
            continue
        if not path:
            p.error("%s needs a file name" % flag)
        if a.sheet is not None:
            p.error("%s cannot be used with --sheet" % flag)
        if is_svg(path):
            p.error("%s writes PNG only; use a name not ending in .svg"
                    % flag)
    named = [("--out", a.out), ("--preview", a.preview)] + extras
    named = [(f, q) for f, q in named if q]
    for i, (f1, p1) in enumerate(named):
        for f2, p2 in named[i + 1:]:
            same = place_key(p1) == place_key(p2)
            if not same and os.path.exists(p1) and os.path.exists(p2):
                same = os.path.samefile(p1, p2)
            if same:
                p.error("%s and %s must be different files" % (f1, f2))
    if a.palette_from is not None:
        for f, q in named:
            if place_key(q) == place_key(a.palette_from) or (
                    os.path.exists(q) and os.path.exists(a.palette_from)
                    and os.path.samefile(q, a.palette_from)):
                p.error("--palette-from and %s must be different files" % f)
    for path in (a.out, a.preview, a.normal, a.roughness, a.ao, a.orm, a.height):
        d = os.path.dirname(path) if path else ""
        if d and not os.path.isdir(d):
            p.error("folder does not exist: " + d)
    for path in (a.out, a.preview, a.normal, a.roughness, a.ao, a.orm, a.height):
        if path and os.path.isdir(path):
            p.error("is a folder, not a file: " + path)
    if a.preview and place_key(a.preview) == place_key(a.out):
        p.error("--out and --preview must be different files")
    if a.sheet is not None:
        if not 1 <= a.sheet <= SHEET_MAX:
            p.error("sheet must be 1..%d" % SHEET_MAX)
        if a.seed < 0:
            p.error("--sheet needs a seed of 0 or more")
        if a.preview:
            p.error("--preview cannot be used with --sheet")
        if is_svg(a.out):
            p.error("--sheet writes PNG only; use an --out not ending in .svg")
        cols, rows, cw, ch, gap = sheet_layout(a.sheet, a.size, a.seed)
        if max(gap + cols * (cw + gap), gap + rows * (ch + gap)) > SHEET_SIDE_MAX:
            p.error("sheet would be wider or taller than %d pixels; "
                    "use a smaller --size or --sheet" % SHEET_SIDE_MAX)
    for path in (a.out, a.preview, a.normal, a.roughness, a.ao, a.orm, a.height):
        if path and not path.lower().endswith((".png", ".svg")):
            print("warning: %s will be written as PNG; only .svg is special"
                  % esc(path), file=sys.stderr)
    if a.palette_from is not None:
        print("palette: " + ",".join(pal))
    # plain save: no text chunks, no timestamps
    if a.sheet is not None:
        outs = [(sheet(a.seed, pal, a.size, a.sheet, a.weave, a.periodic), a.out)]
    else:
        img, grid = _weave(a.seed, pal, a.size, a.weave, a.periodic)
        outs = [(img, a.out)]
        if a.normal:
            outs.append((normal_map(height_field(grid), a.strength), a.normal))
        if a.roughness or a.ao or a.orm or a.height:
            hf = height_field(grid)
            if a.height:
                outs.append((height_map(hf), a.height))
            if a.roughness:
                outs.append((roughness_map(hf, lo, hi), a.roughness))
            if a.ao:
                outs.append((ao_map(hf, a.ao_radius), a.ao))
            if a.orm:
                outs.append((orm_map(hf, a.ao_radius, lo, hi), a.orm))
    if a.preview and a.sheet is None:
        outs.append((preview(img), a.preview))
    # write every file under a temporary name first, then move them into
    # place, so a failed write leaves no partial output
    for im, path in outs:
        if is_svg(path):
            try:
                svg = to_svg(im)
            except SvgTooBig:
                p.error("SVG would be larger than %d MiB; use a smaller "
                        "--size or write PNG (a name not ending in .svg)"
                        % (SVG_MAX_BYTES >> 20))
            outs = [(svg if q == path else i, q) for i, q in outs]
    tmps = []
    try:
        for im, path in outs:
            fd, tmp = tempfile.mkstemp(prefix=".loomwork-", suffix=".part",
                                       dir=os.path.dirname(path) or ".")
            tmps.append((tmp, path))
            with os.fdopen(fd, "wb") as f:
                if isinstance(im, str):
                    f.write(im.encode("ascii"))
                else:
                    im.save(f, format="PNG")
        mask = os.umask(0)
        os.umask(mask)
        for tmp, path in tmps:
            os.chmod(tmp, 0o666 & ~mask)
            os.replace(tmp, path)
    except OSError as e:
        for tmp, _ in tmps:
            if os.path.exists(tmp):
                os.remove(tmp)
        p.error("cannot write output: %s" % (e.strerror or e))

if __name__ == "__main__":
    main()
