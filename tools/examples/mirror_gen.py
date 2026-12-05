# Example generator for check_tiling: mirrored, so opposite edges match (passes).
import argparse
from PIL import Image
p = argparse.ArgumentParser()
p.add_argument("--seed", type=int); p.add_argument("--palette"); p.add_argument("--size", type=int); p.add_argument("--out")
a = p.parse_args()
n = a.size
im = Image.new("RGB", (n, n))
for y in range(n):
    for x in range(n):
        u, v = min(x, n - 1 - x), min(y, n - 1 - y)
        im.putpixel((x, y), ((u * 7 + a.seed) % 256, (v * 5) % 256, (u + v) % 256))
im.save(a.out)
