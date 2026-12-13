#!/usr/bin/env python3
"""Light a loomwork cloth with its own normal map (and optionally its height map).

  python3 -I tools/relight.py NORMAL.png --out OUT.png [--height HEIGHT.png]
         [--cloth CLOTH.png] [--angle 45] [--elevation 45] [--tile 1]

NORMAL.png is the RGB map from `loomwork.py --normal` (+Y up, flat = 128,128,255).
HEIGHT.png (optional) is the 8-bit map from `--height`; it darkens low parts a
little (cavity term). CLOTH.png (optional) supplies the colour; default is grey.
--angle is the direction the light comes FROM in image terms: 0 = right edge,
90 = top, 180 = left, 270 = bottom. --elevation is degrees above the cloth
(1 to 90). --tile N (1 to 4) repeats the lit tile N x N.

Model: ambient + Lambert diffuse, times a height factor. A picture of a model,
not a measured render. Deterministic: no randomness, timestamps or metadata."""
import argparse, math, sys
from PIL import Image

AMBIENT = 0.2
MAX_SIDE = 4096


class Err(Exception):
    pass


def esc(s):
    return ascii(str(s))[1:-1]


def light_vector(angle, elevation):
    a, e = math.radians(angle), math.radians(elevation)
    return (math.cos(e) * math.cos(a), math.cos(e) * math.sin(a), math.sin(e))


def load(path, mode, what):
    try:
        with Image.open(path) as im:
            if im.format != "PNG":
                raise Err("%s %s is not a PNG" % (what, esc(path)))
            if im.size[0] > MAX_SIDE or im.size[1] > MAX_SIDE:
                raise Err("%s %s is larger than %d pixels on a side" % (what, esc(path), MAX_SIDE))
            if im.mode != mode:
                raise Err("%s %s must be %s, it is %s" % (what, esc(path), mode, im.mode))
            im.load()
            return im.copy()
    except Err:
        raise
    except (OSError, ValueError, Image.DecompressionBombError) as e:
        raise Err("cannot read %s %s: %s" % (what, esc(path), esc(type(e).__name__)))


def relight(normal, height=None, cloth=None, angle=45.0, elevation=45.0):
    """normal RGB image, height L or None, cloth RGB or None -> RGB image."""
    for n, im in (("height", height), ("cloth", cloth)):
        if im is not None and im.size != normal.size:
            raise Err("%s map size %s differs from normal map size %s" % (n, im.size, normal.size))
    lx, ly, lz = light_vector(angle, elevation)
    w, h = normal.size
    npx = normal.tobytes()
    hpx = height.tobytes() if height is not None else None
    cpx = cloth.tobytes() if cloth is not None else None
    out = bytearray(w * h * 3)
    for i in range(w * h):
        x = npx[3 * i] / 255 * 2 - 1
        y = npx[3 * i + 1] / 255 * 2 - 1
        z = npx[3 * i + 2] / 255 * 2 - 1
        ln = math.sqrt(x * x + y * y + z * z) or 1.0
        d = max(0.0, (x * lx + y * ly + z * lz) / ln)
        k = AMBIENT + (1 - AMBIENT) * d
        if hpx is not None:
            k *= 0.8 + 0.2 * hpx[i] / 255
        for c in range(3):
            base = cpx[3 * i + c] if cpx is not None else 200
            out[3 * i + c] = min(255, int(base * k + 0.5))
    return Image.frombytes("RGB", (w, h), bytes(out))


def tiled(im, n):
    w, h = im.size
    out = Image.new("RGB", (w * n, h * n))
    for j in range(n):
        for i in range(n):
            out.paste(im, (i * w, j * h))
    return out


def save(im, path):
    try:
        im.save(path, format="PNG", compress_level=6, optimize=False)
    except (OSError, ValueError) as e:
        raise Err("cannot write %s: %s" % (esc(path), esc(type(e).__name__)))


def number(v, name, lo, hi):
    try:
        f = float(v)
    except ValueError:
        raise Err("%s must be a number, got %s" % (name, esc(v)))
    if not (lo <= f <= hi):  # also rejects nan
        raise Err("%s must be between %g and %g, got %s" % (name, lo, hi, esc(v)))
    return f


def main(argv):
    p = argparse.ArgumentParser(description="light a cloth with its normal map")
    p.add_argument("normal")
    p.add_argument("--out", required=True)
    p.add_argument("--height")
    p.add_argument("--cloth")
    p.add_argument("--angle", default="45")
    p.add_argument("--elevation", default="45")
    p.add_argument("--tile", default="1")
    try:
        a = p.parse_args(argv)
    except SystemExit as e:
        return 2 if e.code else 0
    try:
        ang = number(a.angle, "--angle", -3600, 3600)
        ele = number(a.elevation, "--elevation", 1, 90)
        t = number(a.tile, "--tile", 1, 4)
        if t != int(t):
            raise Err("--tile must be a whole number, got %s" % esc(a.tile))
        ins = [a.normal] + [x for x in (a.height, a.cloth) if x]
        if a.out in ins:
            raise Err("--out must differ from the input files")
        nm = load(a.normal, "RGB", "normal map")
        hm = load(a.height, "L", "height map") if a.height else None
        cl = load(a.cloth, "RGB", "cloth") if a.cloth else None
        save(tiled(relight(nm, hm, cl, ang, ele), int(t)), a.out)
    except Err as e:
        print("relight: " + str(e), file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
