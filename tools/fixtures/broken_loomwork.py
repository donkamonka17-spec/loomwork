#!/usr/bin/env python3
"""BROKEN FIXTURE for tools/check_tiling.py: the left-right mirror is replaced by a wrap, so seams do not match. Not for use."""
import argparse
import random
from PIL import Image

PALETTES = {
    "indigo": ["#14213d", "#274c77", "#6096ba", "#a3cef1", "#e7ecef", "#c9a227"],
    "madder": ["#3d0c11", "#8c2f39", "#b23a48", "#e5a98f", "#f6e8d8", "#2f4858"],
    "moss":   ["#1b2a1f", "#3a5a40", "#588157", "#a3b18a", "#dad7cd", "#8d6b3f"],
    "ember":  ["#1d1a2f", "#6a2c70", "#b83b5e", "#f08a5d", "#f9ed69", "#eeeeee"],
    "slate":  ["#212529", "#495057", "#868e96", "#ced4da", "#f1f3f5", "#c2255c"],
}


def hexrgb(h):
    return tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))


def build(seed, palette, size):
    rng = random.Random(seed)
    cols = [hexrgb(c) for c in PALETTES[palette]]
    half = (size + 1) // 2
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
    q = [[None] * half for _ in range(half)]
    for y in range(half):
        for x in range(half):
            a, b = warp[x], weft[y]
            over = ((x + y) // 1 % (2 * twill)) < twill
            if mode == 1:
                over = ((x // block) + (y // block)) % 2 == 0
            elif mode == 2:
                over = (x // block + y // block) % 2 == 0 and over or \
                       (x // block + y // block) % 2 == 1 and not over
            c = cols[a] if over else cols[b]
            # diamond stitch accent
            d = abs(x - half // 2) % block + abs(y - half // 2) % block
            if d == block // 2:
                c = tuple((v * 3 + 255) // 4 if (x + y) % 2 else v * 3 // 4
                          for v in c)
            q[y][x] = c
    img = Image.new("RGB", (size, size))
    px = img.load()
    for y in range(size):
        for x in range(size):
            qx = x % half
            qy = y if y < half else size - 1 - y
            px[x, y] = q[qy][qx]
    return img


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--palette", default="indigo", choices=sorted(PALETTES))
    p.add_argument("--size", type=int, default=256)
    p.add_argument("--out", required=True)
    a = p.parse_args()
    if not 8 <= a.size <= 4096:
        p.error("size must be 8..4096")
    # plain save: no text chunks, no timestamps
    build(a.seed, a.palette, a.size).save(a.out, format="PNG")


if __name__ == "__main__":
    main()
