# Example generator for check_tiling: periodic wrap. Coordinates are taken
# mod n-1, so column 0 and column n-1 get the same value (passes).
import argparse
from PIL import Image
p = argparse.ArgumentParser()
p.add_argument("--seed", type=int); p.add_argument("--palette"); p.add_argument("--size", type=int); p.add_argument("--out")
a = p.parse_args()
n = a.size
m = max(n - 1, 1)
im = Image.new("RGB", (n, n))
for y in range(n):
    for x in range(n):
        u, v = x % m, y % m
        im.putpixel((x, y), ((u * 3 + v * 2 + a.seed) % 256, (u * 2 - v) % 256, ((u + v) // 2) % 256))
im.save(a.out)
